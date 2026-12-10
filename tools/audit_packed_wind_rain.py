"""Replay ladder and open-floor wind/rain cases, including both sides of the target lock."""

import argparse, gzip, itertools, json
from pathlib import Path
from PIL import Image, ImageDraw, ImageChops
from audit_packed_roar import load_engine
from audit_packed_ice_floor import paint
from runtime import native
from experience import LEVELS

SPOTS = [(x, False) for x in [160, 400, 410, 550, 560, 800]] + [
    (x, True) for x in [98, 160, 800, 862]
]
FRAME = """function(ctx,save,id,x,high,t,action)
 local C=ctx.C;local s=C.restore(save,16);ctx.bindState(s);C.enterStoryNode(s,'andrius-wolf-ring')
 local w,spec=C.currentWeeklyBoss(s)
 w.phase,w.stage,w.index,w.cast='combat','P2',id=='WA08' and 2 or 3,nil
 w.awakened,w.transitioned=true,true;w.primary.x=480;s.actors[2].hp=0
 local a=s.actors[1];a.x,a.y,a.ground,a.inv,a.dir=x,high and spec.platforms[2].y or 480,true,0,x<480 and -1 or 1
 for n=1,t do
  if n==72 and (action=='drop' or action=='dodge' or action=='jump') then C.action(s,action) end
  C.step(s,1/60,{right=action=='right',left=action=='left'})
 end
 local c=w.cast
 if action~='paint' then return {points=c.points,floor=c.floorY,start=c.startX,finish=c.finishX,x=a.x,y=a.y} end
 local f=C.frame(s,'sprite','h64c32')
 ctx.cold();local full,width=ctx.fit(f,5504);local count=0
 for i=#f.draws,1,-1 do
  local d=f.draws[i]
  local edge=false;for _,edgeX in ipairs({40,867.2}) do for j=0,3 do if d.x and math.abs(d.x-edgeX-j*16)<.01 then edge=true end end end
  local badge=id=='WA09' and d.kind=='rect' and d.color=='#74ddff' and ((d.h==7 and d.w==9 and d.y==250) or (d.h==6 and d.w==3 and d.y==257))
  if badge or d.kind=='rect' and d.h==3 and d.w==9 and ((id=='WA08' and d.color=='#b9f4d966' and (d.y==452 or d.y==355)) or (id=='WA09' and d.color=='#74ddff' and not edge and (c.floorY and d.y==c.floorY-4))) then
   table.remove(f.draws,i);count=count+1
  end
 end
 return full,ctx.raster(f,width,width*9/16),width,count
end"""


def sample(directory, out, label):
    vm, ctx = load_engine(directory, directory)
    view = (directory / "MapleView.lua").read_text(encoding="utf8")
    divider = "local workshop,workshopIndex=nil,1"
    assert view.count(divider) == 1
    vm.execute(
        view.split(divider)[0]
        + "ctx.bindState=function(v)s=v end;ctx.fit=fitForeground;ctx.raster=raster;ctx.cold=function() lastWidth,lastBudget,probeIn=640,0,0 end\nend"
    )(ctx)
    c = ctx.C
    s = c.new(16)
    ctx.bindState(s)
    c.action(s, "story_start")
    c.grantExp(s, LEVELS[23]["maple_reference_total_exp_to_reach"], "quest")
    save = c.checkpoint(s)
    test = vm.execute(
        Path(__file__)
        .with_name("audit_andrius_late_cues.lua")
        .read_text(encoding="utf-8-sig")
    )
    rows = []
    summary = {}
    pics = []
    tracking = []
    panels = {}
    scene = vm.eval(FRAME)
    for move in ["WA08", "WA09"]:
        for x, high in SPOTS:

            def replay(r, d, still):
                row = native(test(c, save, move, x, high, r, d, still, 5))
                row["hits"] = row["hits"] or []
                rows.append(row)
                return row

            ctrl = replay(0, 0, True)
            for r, d in itertools.product([15, 24], [0, 15, 30]):
                v = replay(r, d, False)
                if ctrl["hits"] and v.get("input"):
                    v["margin"] = ctrl["hits"][0]["frame"] - v["input"]
            cue = ctrl["cue"] - 1
            for t in sorted({cue, ctrl["locked"]-1, 26 if move == "WA08" else 71}):
                full, filtered, width, count = scene(
                    ctx, save, move, x, high, t, "paint"
                )
                im = paint(full, width)
                base = paint(filtered, width)
                pixels = sum(
                    ImageChops.difference(im, base).convert("L").histogram()[1:]
                )
                assert (pixels > 0) == (cue <= t), (
                    move,
                    x,
                    high,
                    cue,
                    t,
                    count,
                    pixels,
                )
                pics.append(
                    dict(
                        move=move,
                        x=x,
                        high=high,
                        tick=t,
                        lock=cue,
                        width=width,
                        slots=len(full),
                        changedPixels=pixels,
                        rectangles=count,
                    )
                )
                if x == 400 and not high:
                    panels[move, t] = im.resize(
                        (640, 360), Image.Resampling.NEAREST
                    ).crop((0, 150, 640, 345))
        for x, high in [
            (160, True),
            (800, True),
            (400, False),
            (215, True),
            (745, True),
        ]:
            for action in ["idle", "left", "right", "jump", "drop", "dodge"]:
                tracking.append(
                    dict(
                        move=move,
                        x=x,
                        high=high,
                        action=action,
                        **{
                            "state": native(scene(ctx, save, move, x, high, 74, action))
                        },
                    )
                )
    for move, r, d in itertools.product(["WA08", "WA09"], [15, 24], [0, 15, 30]):
        g = [
            v
            for v in rows
            if v["id"] == move
            and not v["still"]
            and v["reaction"] == r
            and v["delay"] == d
        ]
        summary[f"{move}/{r}+{d}"] = {
            "safe": sum(not v["hits"] for v in g),
            "minMargin": min(v["margin"] for v in g if "margin" in v),
        }
    (out / (label + "-rows.json.gz")).write_bytes(
        gzip.compress(json.dumps(rows, separators=(",", ":")).encode(), mtime=0)
    )
    return {"pictures": pics, "tracking": tracking, "summary": summary}, rows, panels


def main():
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("label", choices=["parent", "candidate"])
    p.add_argument("out", type=Path)
    a = p.parse_args()
    a.out.mkdir(exist_ok=True, parents=True)
    evidence, rows, panels = sample(a.directory, a.out, a.label)
    (a.out / (a.label + ".json")).write_text(
        json.dumps(evidence, indent=2), encoding="utf8"
    )
    for (move, t), img in panels.items():
        img.save(a.out / f"{a.label}-{move}-{t}.png")


if __name__ == "__main__":
    main()
