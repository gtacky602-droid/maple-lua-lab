"""Count floor-line pixels that survive the Web canvas compositor at the actual cue onset."""

import argparse
import base64
import io
import json
import threading
from pathlib import Path

from measure_p2_boss_web import (
    CASES,
    LOCK,
    SESSIONS,
    LabServer,
    Quiet,
    prepare,
    roster,
    sync_playwright,
)
from PIL import Image, ImageDraw


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--game-root", type=Path, required=True)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    entry = next(b for b in roster() if b["bossId"] == CASES["andrius"]["boss"])
    results = []
    panels = []
    with (
        LabServer(
            ("127.0.0.1", 0),
            Quiet,
            daily_path=":memory:",
            ranking_path=":memory:",
            p2_trial=True,
        ) as server,
        sync_playwright() as pw,
    ):
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(
            channel="chrome", headless=True, args=["--disable-gpu"]
        )
        page = browser.new_page(viewport={"width": 1200, "height": 940})
        body = (a.game_root / "app.js").read_text(
            encoding="utf8"
        ) + "\nwindow.__qaDraw = draw;"
        page.route(
            "**/app.js",
            lambda route: route.fulfill(
                status=200, content_type="text/javascript", body=body
            ),
        )
        page.goto(f"http://127.0.0.1:{server.server_port}/")
        page.wait_for_function(
            "!!window.lab?.frame && typeof window.__qaDraw === 'function'"
        )
        page.evaluate("window.requestAnimationFrame=()=>0")
        page.wait_for_timeout(300)
        for move, old, index in [("WA04", 42, 4), ("WA05", 54, 5)]:
            for lock, capture in [(old, 24), (24, 24), (old, old)]:
                for x in (
                    (520,)
                    if capture < lock
                    else (40, 200, 360, 440, 480, 520, 600, 760, 920)
                ):
                    sid = page.evaluate(
                        "async()=> (await(await fetch('/api/frame',{method:'POST',body:JSON.stringify({steps:0})})).json()).session"
                    )
                    try:
                        with LOCK:
                            prepare(sid, CASES["andrius"], entry, "p2", 7244183)
                            env = SESSIONS[sid]
                            s, core, lua = (env[k] for k in ("state", "core", "lua"))
                            w, sp = core.currentWeeklyBoss(s)
                            sp.moves[move].lock = lock
                            w.phase = "combat"
                            w.stage = "P1"
                            w.index = index
                            w.cast = None
                            s.actors[1].x = x
                            s.actors[1].y = 480
                            s.actors[1].dir = 1 if x < 480 else -1
                            for _ in range(capture):
                                core.step(s, 1 / 60, lua.table())
                            assert w.cast.move.id == move and (
                                (w.cast.left is not None) == (capture >= lock)
                            )
                        png = page.evaluate(
                            """async sid=>{
                  const f=await(await fetch('/api/frame',{method:'POST',body:JSON.stringify({session:sid,steps:0,render:'sprite'})})).json();
                  const c=document.getElementById('game'),ctx=c.getContext('2d');
                  const pattern=d=>d.kind==='rect' && d.color==='#74ddff' && d.y===476 && d.h===3;
                  const paint=()=>window.__qaDraw(f);
                  paint(); await Promise.all(Array.from(document.images).filter(i=>!i.complete).map(i=>i.decode().catch(()=>{})));
                  await new Promise(r=>setTimeout(r,120));paint();
                  const colored=ctx.getImageData(0,476,960,3).data;const uri=c.toDataURL('image/png');
                  const pieces=f.draws.filter(pattern);f.draws=f.draws.filter(d=>!pattern(d));paint();
                  const plain=ctx.getImageData(0,476,960,3).data;let different=0;const spans=[];
                  for(let x=0;x<960;x++){let any=false;for(let y=0;y<3;y++){let p=4*(y*960+x);if(colored[p]!==plain[p]||colored[p+1]!==plain[p+1]||colored[p+2]!==plain[p+2]){different++;any=true}}
                    if(any){const prev=spans[spans.length-1];if(prev && x===prev[1]+1)prev[1]=x;else spans.push([x,x]);}}
                  return {uri,pieces:pieces.length,changedPixels:different,survivingX:spans};
                }""",
                            sid,
                        )
                        im = Image.open(
                            io.BytesIO(
                                base64.b64decode(png.pop("uri").split(",", 1)[1])
                            )
                        )
                        results.append(
                            dict(move=move, cue=lock, capture=capture, startX=x, **png)
                        )
                        if x == 520:
                            panels.append(
                                (
                                    f"{move} / lock {lock} / frame {capture} / visible {png['changedPixels']} px",
                                    im.copy(),
                                )
                            )
                    finally:
                        with LOCK:
                            SESSIONS.pop(sid, None)
        browser.close()
        server.shutdown()
    atlas = Image.new("RGB", (960 * 3, 280 * 2), "#202534")
    draw = ImageDraw.Draw(atlas)
    for i, (title, im) in enumerate(panels):
        ox = (i % 3) * 960
        oy = (i // 3) * 280
        atlas.paste(im.crop((0, 250, 960, 505)), (ox, oy + 24))
        draw.text((ox + 8, oy + 5), title, fill="white")
    atlas.save(a.out / "wolf-floor-compositor.png")
    (a.out / "wolf-floor-pixels.json").write_text(
        json.dumps(results, indent=2), encoding="utf8"
    )
    assert all((r["changedPixels"] > 0) == (r["capture"] >= r["cue"]) for r in results)


if __name__ == "__main__":
    main()
