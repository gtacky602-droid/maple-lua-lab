"""Replay the recorded Lua draw lists in the normal Web canvas for visual inspection."""
import functools
import gzip
import hashlib
import http.server
import json
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from p2_wolf_blade_probe import OUT

def render(folder=None):
    folder=folder or OUT/"captures"
    root=Path(__file__).resolve().parents[1]
    handler=functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root))
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),handler) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(headless=True,channel="chrome",args=["--disable-gpu"])
        receipts=[]
        graph=json.loads(gzip.decompress((OUT/"captures/story-graph.json.gz").read_bytes()))
        for path in sorted(folder.glob("*.json.gz")):
            if path.name=="story-graph.json.gz":continue
            raw=path.read_bytes()
            f=json.loads(gzip.decompress(raw))
            f.update(storyGraph=graph,session="saved-visual",lua_ms=0,lua_kb=0) # Offline replay omits server performance counters.
            for node in (f.get("storyGraph") or {}).get("nodes",[]):
                if not node.get("exits"):node["exits"]=[]
            page=browser.new_page(viewport={"width":1280,"height":920})
            page.route("**/api/frame",lambda route:route.fulfill(content_type="application/json",body=json.dumps(f,ensure_ascii=False)))
            page.goto(f"http://127.0.0.1:{server.server_port}/")
            try:page.wait_for_function("t => window.lab?.frame?.t === t",arg=f["t"],timeout=10000)
            except Exception as error:raise RuntimeError(page.locator("#status").inner_text()) from error
            image=folder/(path.name.split(".")[0]+".png")
            page.locator("#game,canvas").first.screenshot(path=str(image))
            page.close()
            receipts.append(dict(frame=path.name,sha256=hashlib.sha256(raw).hexdigest(),png=image.name,t=f["t"],cast=(f.get("weeklyBoss") or {}).get("tick"),active=f["active"]))
        browser.close()
        server.shutdown()
    (folder/"frames.json").write_text(json.dumps(receipts,indent=2)+"\n",encoding="utf8")

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--folder",type=Path)
    render(p.parse_args().folder)
