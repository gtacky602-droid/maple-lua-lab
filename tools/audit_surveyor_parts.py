"""Sample Surveyor poses and replay actual damage, zones, and the foreground fitted by the stage."""

import argparse, gzip, hashlib, json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageColor

bootstrap = argparse.ArgumentParser(add_help=False)
bootstrap.add_argument(
    "--game-root", type=Path, default=Path(__file__).resolve().parents[1]
)
sys.path.insert(0, str(bootstrap.parse_known_args()[0].game_root.resolve()))
from runtime import native, runtime
from audit_packed_roar import load_engine


def native_image(runs, width):
    im = Image.new("RGB", (width, width * 9 // 16), "#293640")
    d = ImageDraw.Draw(im, "RGBA")
    scale = width / 960
    for r in runs.values():
        x, y, w, h, color = [r[i] for i in range(1, 6)]
        l, t, bottomx, bottomy = [round(u * scale) for u in (x, y, x + w, y + h)]
        if bottomx > l and bottomy > t:
            d.rectangle(
                (l, t, bottomx - 1, bottomy - 1),
                fill=ImageColor.getcolor(color, "RGBA"),
            )
    return im.resize((960, 540), Image.Resampling.NEAREST)


from experience import LEVELS

BASE = """function(C,ctx,exp,stage,seq,side)
 local s=C.new(16); if ctx then ctx.bind(s) end
 C.action(s,'story_start');C.grantExp(s,exp,'quest');C.enterStoryNode(s,'liyue-harbor')
 C.action(s,'story_accept:surveyor-inspection');C.enterStoryNode(s,'tide-calibration-hall')
 local w=s.weeklySlots['original-tide-surveyor']; w.intro,w.transition,w.stage,w.sequence=0,0,stage,seq
 local b=w.primary;local a=s.actors[1];a.x,a.y,a.ground,a.inv=b.x+70*side,480,true,0;s.actors[2].hp=0
 C.step(s,1/60,{});return s,w
end"""


def web_image(frame):
    im = Image.new("RGB", (960, 540), "#293640")
    g = ImageDraw.Draw(im, "RGBA")
    for v in frame.draws.values():
        if v.kind == "rect":
            g.rectangle(
                (v.x, v.y, v.x + v.w - 0.001, v.y + v.h - 0.001),
                fill=ImageColor.getcolor(v.color, "RGBA"),
            )
        elif v.kind == "rect_runs":
            for r in frame.rectBatches[v.batch].values():
                x, y, w, h, color = [r[i] for i in range(1, 6)]
                if v.flip:
                    x = v.gridWidth - x - w
                l = v.x + x * v.w / v.gridWidth
                t = v.y + y * v.h / v.gridHeight
                g.rectangle(
                    (
                        l,
                        t,
                        l + w * v.w / v.gridWidth - 0.001,
                        t + h * v.h / v.gridHeight - 0.001,
                    ),
                    fill=ImageColor.getcolor(color, "RGBA"),
                )
    return im


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    p.add_argument("--game-root", type=Path)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.packed:
        vm, ctx = load_engine(a.packed, a.packed)
        c = ctx.C
        view = (a.packed / "MapleView.lua").read_text(encoding="utf8")
        mark = "local workshop,workshopIndex=nil,1"
        assert view.count(mark) == 1
        vm.execute(
            view.split(mark)[0]
            + "ctx.bind=function(v)s=v end;ctx.fit=fitForeground;ctx.cold=function() lastWidth,lastBudget,probeIn=640,0,0 end\nend"
        )(ctx)
    else:
        vm, c = runtime()
        ctx = None
    observe = vm.eval("""function(C,s,mode)
  local original=C.drawSurveyorArt;local body={}
  C.drawSurveyorArt=function(f,...)
   local start=#f.draws+1
   original(f,...)
   for i=start,#f.draws do body[#body+1]=f.draws[i] end
  end
  local frame=C.frame(s,mode,'h48c32');C.drawSurveyorArt=original
  return frame,body
 end""")
    make = vm.eval(BASE)
    rows = []
    samples = []
    pulse = []
    check = vm.eval("""function(C,s,cast)
  local f=C.frame(s,'sprite','h48c32');local counts={};local total=0
  for _,d in ipairs(f.draws) do
   if d.kind=='rect' and (d.color=='#68b5f2' or d.color=='#42b0d8' or d.color=='#195589' or d.color=='#5ccbed') then
    local inside=false
    for _,q in ipairs(cast.zones) do
     if cast.tick>=q.at-cast.move.warning and cast.tick<q.untilTick and d.x>=q.left and d.y>=q.top and d.x+d.w<=q.right and d.y+d.h<=q.bottom then inside=true end
    end
    assert(inside,'pulse outside visible attack zone');counts[d.color]=(counts[d.color] or 0)+1;total=total+1
   end
  end
  return total,counts
 end""")
    exp = LEVELS[29]["maple_reference_total_exp_to_reach"]
    for n, move in enumerate(
        ("TS01", "TS02", "TS03", "TS04", "TS05", "TS06", "TS07", "TS08", "TS09")
    ):
        for side in (-1, 1):
            s, w = make(c, ctx, exp, n // 3 + 1, n % 3 + 1, side)
            cast = w.cast
            assert cast.move.id == move
            z = cast.zones[1]
            desired = {1, max(2, z.at - 12), z.at, z.untilTick - 1, z.untilTick}
            original = cast
            while w.cast is not None and w.cast.move.id == move:
                tick = cast.tick
                rows.append(
                    [
                        move,
                        side,
                        tick,
                        s.actors[1].hp,
                        w.primary.hp,
                        [
                            [q.left, q.right, q.top, q.bottom, q.at, q.untilTick]
                            for q in cast.zones.values()
                        ],
                    ]
                )
                if move in ("TS03", "TS07"):
                    count, colors = check(c, s, cast)
                    pulse.append([move, side, tick, count, native(colors)])
                if (
                    tick in desired
                    and side == -1
                    and move in ("TS01", "TS03", "TS04", "TS05", "TS07")
                ):
                    frame, body = observe(c, s, "sprite" if ctx else "rect")
                    if ctx:
                        ctx.cold()
                        runs, width = ctx.fit(frame, 5504)
                        im = native_image(runs, width)
                        cost = len(runs)
                    else:
                        im = web_image(frame)
                        width = 960
                        cost = len(frame.draws)
                    path = f"{move}-{tick}.png"
                    if move in ("TS03", "TS07"):
                        im.save(a.out / ("full-" + path))
                    im.crop(
                        (
                            max(0, int(w.primary.x) - 165),
                            302,
                            min(960, int(w.primary.x) + 165),
                            490,
                        )
                    ).save(a.out / path)
                    frame.draws = body
                    if ctx:
                        ctx.cold()
                        isolated, bodywidth = ctx.fit(frame, 5504)
                        bodypic = native_image(isolated, bodywidth)
                    else:
                        bodypic = web_image(frame)
                    bodypic.crop(
                        (int(w.primary.x) - 125, 318, int(w.primary.x) + 125, 488)
                    ).save(a.out / ("body-" + path))
                    samples.append(
                        {
                            "move": move,
                            "tick": tick,
                            "cost": cost,
                            "width": width,
                            "image": path,
                        }
                    )
                c.step(s, 1 / 60, vm.table())
    (a.out / "pulse.json.gz").write_bytes(
        gzip.compress(
            json.dumps(pulse, sort_keys=True, separators=(",", ":")).encode(), mtime=0
        )
    )
    out = json.dumps(rows, separators=(",", ":")).encode()
    (a.out / "trace.json.gz").write_bytes(gzip.compress(out, mtime=0))
    (a.out / "report.json").write_text(
        json.dumps(
            {
                "traceSha256": hashlib.sha256(out).hexdigest(),
                "rows": len(rows),
                "samples": samples,
                "pulseFrames": len(pulse),
                "maxPulseRects": max(q[3] for q in pulse),
                "pulseSha": hashlib.sha256(
                    json.dumps(pulse, sort_keys=True).encode()
                ).hexdigest(),
            },
            indent=2,
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    main()
