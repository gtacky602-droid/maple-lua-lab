"""Render the Web warning colors with the same canvas functions used by app.js."""
import argparse
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

parser=argparse.ArgumentParser()
parser.add_argument("out",type=Path)
args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
with ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root))) as host,sync_playwright() as pw:
    threading.Thread(target=host.serve_forever,daemon=True).start()
    chrome=pw.chromium.launch(headless=True,channel="chrome")
    try:
        page=chrome.new_page()
        page.route("**/probe",lambda route:route.fulfill(status=200,body="<canvas width=4 height=1></canvas>",content_type="text/html"))
        page.goto(f"http://127.0.0.1:{host.server_port}/probe")
        records=page.evaluate("""async()=>{
          const {combatOpacity,drawCombatRect}=await import('/sprite-images.js');
          const ctx=document.querySelector('canvas').getContext('2d'), rows=[];
          for(const [color,opacity] of [['#ffe3a8',.19],['#ff875c',.38]]){
            const d={kind:'rect',color,opacity,x:1,y:0,w:2,h:1};
            ctx.globalAlpha=1;ctx.fillStyle='#29243b';ctx.fillRect(0,0,4,1);
            ctx.fillStyle='#f4bb85';ctx.fillRect(2,0,2,1);
            ctx.globalAlpha=combatOpacity(d);drawCombatRect(ctx,d);
            rows.push({color,opacity,actualAlpha:ctx.globalAlpha,pixels:[0,1,2,3].map(x=>[...ctx.getImageData(x,0,1,1).data])});
          }
          return rows;
        }""")
    finally:
        chrome.close()
        host.shutdown()
for r in records:
    assert abs(r["actualAlpha"]-r["opacity"])<1e-6
    rgb=bytes.fromhex(r["color"][1:])
    for outside,inside in ((0,1),(3,2)):
        under=r["pixels"][outside]
        expected=[round(c*r["opacity"]+u*(1-r["opacity"])) for c,u in zip(rgb,under)]
        assert max(abs(a-b) for a,b in zip(expected,r["pixels"][inside]))<=2
args.out.parent.mkdir(exist_ok=True,parents=True)
args.out.write_text(json.dumps(records,indent=2)+"\n",encoding="utf8")
print("Canvas blended both Web warning opacities on both under-colors.")
