"""Time Ronova shadow retrieval and the open gate with delayed real Web inputs."""
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import threading

from playwright.sync_api import sync_playwright
from measure_web_ronova_latency import args, game, HERE, LEVELS, Handler, LabServer, LOCK, SESSIONS


class Shadows(Handler):
    protocol_version="HTTP/1.1"
    disable_nagle_algorithm=True
    def log_request(self,*args):
        pass
    def send_json(self,status,result,ranking_cookie=None,*,frame=False):
        if frame and self.headers.get("X-Audit-Shadows")=="1":
            view=result["endgameRun"];a=result["actors"][0]
            result=dict(x=a["x"],hp=a["hp"],view={key:view.get(key) for key in
                ("card","tick","shadows","found","gate","hint","goal","status","phase")},
                revision=result["storyGraphRevision"],
                events=[e for e in result["events"] if "verdict" in e["kind"] or "authority_lethal" in e["kind"]])
        super().send_json(status,result,ranking_cookie,frame=frame)


def fixed(sid,key,x):
    with LOCK:
        e=SESSIONS[sid];core=e["core"];lua=e["lua"]
        state=core.new(12);e["state"]=state
        core.action(state,"story_start")
        core.grantExp(state,LEVELS[199]["maple_reference_total_exp_to_reach"],"quest")
        core.enterStoryNode(state,"snezhnaya-hub");core.action(state,"story_accept:stygian-ronova-commission")
        core.enterStoryNode(state,"sne-stygian-last-gate");core.action(state,"stygian_start:ronova:extreme:troupe")
        run=state.endgameRun
        assert run.rules.level==200 and run.status=="fighting"
        a=state.actors[1];a.x=x;a.y=480;a.vy=0;a.ground=True
        run.phase="ready";run.rest=0;run.protected=0;run.stage=4 if key=="RN08" else 2
        if run.stage==2:
            run.index=next(i for i,v in run.orders[2].items() if v==key)
        core.step(state,1/60,lua.table_from({}))
        assert run.cast.key==key and run.cast.t==0


def main():
    entries=json.loads((game/"docs/stygian-motion-v1/MANIFEST.json").read_text(encoding="utf8"))["entries"]
    cards={e["id"]:e for e in entries if e["boss"]=="ronova" and e["id"] in ("RN06","RN08")}
    data=json.loads((game/"content/stygian-matches.json").read_text(encoding="utf8"))["matches"]["ronova"]["arena"]
    starts=[data["left"]+8,480,data["right"]-8]
    args.output.mkdir(parents=True,exist_ok=True)
    script=(HERE/"tools/web_ronova_shadow_queue.js").read_text(encoding="utf8")
    protocol=dict(build=subprocess.check_output(["git","rev-parse","HEAD"],cwd=game,text=True).strip(),
        driverHash=hashlib.sha256(script.encode()+Path(__file__).read_bytes()).hexdigest(),cards=cards,
        mode="extreme",level=200,reactions=list(range(15,25)),queuedDelay=[0,15,30],starts=starts)
    (args.output/"protocol.json").write_text(json.dumps(protocol,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    rows=[]
    with LabServer(("127.0.0.1",args.port),Shadows,daily_path=":memory:",ranking_path=":memory:") as server,sync_playwright() as pw:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(channel="chrome",headless=True,args=["--disable-gpu"])
        try:
            page=browser.new_page();page.goto(f"http://127.0.0.1:{server.server_port}/")
            page.wait_for_function("window.lab?.frame",timeout=60000);page.evaluate("window.requestAnimationFrame=()=>0")
            sid=page.evaluate("async()=> (await (await fetch('/api/frame',{method:'POST',body:'{}'})).json()).session")
            for key,x,lag,reaction in itertools.product(cards,starts,(0,15,30),range(15,25)):
                fixed(sid,key,x)
                judge=next(w[0] for w in cards[key]["active_windows"] if w[2]=="authority_lethal")
                row=page.evaluate(script,dict(sid=sid,key=key,x=x,lag=lag,reaction=reaction,judge=judge))
                rows.append(row)
                if reaction==24:
                    (args.output/"trials.json").write_text(json.dumps(rows,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf8")
                    print(key,x,lag,sum(r["survived"] for r in rows[-10:]),"/10",flush=True)
        finally:
            browser.close();server.shutdown()
    assert len(rows)==180

if __name__=="__main__":
    main()
