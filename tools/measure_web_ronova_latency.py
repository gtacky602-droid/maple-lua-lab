"""Queue RN05 movement after a measured warning using the real Web frame endpoint."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
import threading

from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument("--game-root",type=Path,default=HERE)
parser.add_argument("--port",type=int,default=8981)
parser.add_argument("--output",type=Path,required=True)
args=parser.parse_args()
game=args.game_root.resolve()
sys.path.insert(0,str(game))
from experience import LEVELS
from runtime import ROOT
from server import Handler,LabServer,LOCK,SESSIONS
assert ROOT.resolve()==game, (ROOT,game)


class AuditHandler(Handler):
    protocol_version="HTTP/1.1"
    disable_nagle_algorithm=True
    def log_request(self,*args):
        pass
    def send_json(self,status,result,ranking_cookie=None,*,frame=False):
        if frame and self.headers.get("X-RN05-Audit")=="1":
            room=result.get("endgameRun",{})
            actor=result["actors"][0]
            result=dict(session=result["session"],revision=result["storyGraphRevision"],x=actor["x"],hp=actor["hp"],mode=room.get("mode"),card=room.get("card"),
                tick=room.get("tick"),hint=room.get("hint"),areas=room.get("areas",[]),t=result["t"],
                events=[e for e in result.get("events",[]) if e.get("kind")=="stygian:ronova:authority_lethal"])
        super().send_json(status,result,ranking_cookie,frame=frame)


def fixed_start(sid,x):
    with LOCK:
        env=SESSIONS[sid];core,lua=env["core"],env["lua"]
        s=core.new(12);env["state"]=s
        core.action(s,"story_start")
        core.grantExp(s,LEVELS[199]["maple_reference_total_exp_to_reach"],"quest")
        core.enterStoryNode(s,"snezhnaya-hub");core.action(s,"story_accept:stygian-ronova-commission")
        core.enterStoryNode(s,"sne-stygian-last-gate");core.action(s,"stygian_start:ronova:extreme:troupe")
        r=s.endgameRun
        assert r.status=="fighting" and r.rules.level==200
        a=s.actors[1];a.x=x;a.y=480;a.vy=0;a.ground=True
        r.phase="ready";r.rest=0;r.protected=0;r.stage=2
        r.index=next(i for i,v in r.orders[2].items() if v=="RN05")
        core.step(s,1/60,lua.table_from({}))
        assert r.cast.key=="RN05" and r.cast.t==0


def main():
    doc="docs/stygian-motion-v1/MANIFEST.json"
    cards=json.loads((game/doc).read_text(encoding="utf8"))["entries"]
    card=next(c for c in cards if c["boss"]=="ronova" and c["id"]=="RN05")
    lane=json.loads((game/"content/stygian-matches.json").read_text(encoding="utf8"))["matches"]["ronova"]["arena"]
    lock=card["lock_ticks"][0]
    window=next(w for w in card["active_windows"] if w[2]=="authority_lethal")
    runner=(HERE/"tools/web_ronova_latency.js").read_text(encoding="utf8")
    args.output.mkdir(parents=True,exist_ok=True)
    build=subprocess.check_output(["git","rev-parse","HEAD"],cwd=game,text=True).strip()
    paths=[doc,"content/stygian-matches.json","stygian-ronova.lua","stygian-ronova-moves.lua","stygian-ronova-view.lua"]
    manifest=dict(build=build,sourceSha256={p:hashlib.sha256((game/p).read_bytes()).hexdigest() for p in paths},
        protocol="Chrome fetch /api/frame, 1/60 s per input tick; no wall-clock latency claim",
        runnerHash=hashlib.sha256(Path(__file__).read_bytes()+runner.encode()).hexdigest(),
        boss="ronova",card="RN05",mode="extreme",level=200,lockTick=lock,activeWindow=window[:2],
        reactionTicks=list(range(15,25)),queueTicks=[0,15,30],startXs=[lane["left"]+8,480,lane["right"]-8])
    (args.output/"protocol.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf8")
    rows=[]
    with LabServer(("127.0.0.1",args.port),AuditHandler,daily_path=":memory:",ranking_path=":memory:") as server,sync_playwright() as pw:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(channel="chrome",headless=True,args=["--disable-gpu"])
        try:
            page=browser.new_page();page.goto(f"http://127.0.0.1:{server.server_port}/")
            page.wait_for_function("window.lab?.frame",timeout=60000)
            page.evaluate("window.requestAnimationFrame=()=>0")
            sid=page.evaluate("async()=> (await (await fetch('/api/frame',{method:'POST',body:'{}'})).json()).session")
            for start,lag,reaction in itertools.product(manifest["startXs"],manifest["queueTicks"],manifest["reactionTicks"]):
                fixed_start(sid,start)
                row=page.evaluate(runner,dict(sid=sid,start=start,lag=lag,reaction=reaction,lock=lock,end=window[1]))
                rows.append(row)
                if reaction==24:
                    (args.output/"trials.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
                    print(start,lag,sum(x["survived"] for x in rows[-10:]),"/10",flush=True)
        finally:
            browser.close();server.shutdown()
    assert len(rows)==90


if __name__=="__main__":
    main()
