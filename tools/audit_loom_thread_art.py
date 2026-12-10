"""Replay four loom moves including broken sources, core exposure and delayed reweaving."""

import argparse, gzip, json, hashlib, sys
from pathlib import Path
from PIL import ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit_surveyor_parts import native_image, web_image
from audit_packed_roar import load_engine
from runtime import runtime, native
from experience import LEVELS

SETUP = """function(C,ctx,exp,id,side,broken)
 local s=C.new(16);if ctx then ctx.bind(s) end
 C.action(s,'story_start');C.grantExp(s,exp,'quest');C.enterStoryNode(s,'liyue-harbor')
 C.action(s,'story_accept:loom-stopped');C.enterStoryNode(s,'buried-weaving-room')
 local w=s.weeklySlots['original-twin-shuttle-loom'];w.intro=0
 local spec=C.frame(s,'sprite','legacy').weeklyBoss
 local _,m=C.currentWeeklyBoss(s)
 local list=m.rotation;if id=='LW04' then w.cycle=1;list=m.rewiredRotation end
 for i,key in ipairs(list) do if key==id then w.rotationIndex=i;break end end
 if broken>0 then w.shuttles[broken].hp=0 end
 local a=s.actors[1];a.x,a.y,a.hp,a.inv,a.ground=side<0 and 275 or 685,id=='LW04' and 380 or 480,a.maxhp,0,true;s.actors[2].hp=0
 C.step(s,1/60,{});assert(w.cast.move.id==id)
 return s,w
end"""
CHECK = """function(C,s,w)
 local f=C.frame(s,'sprite','h48c32');local hits={};local cnt=0;local visible={}
 for _,d in ipairs(f.draws)do
  if d.kind=='rect' and (d.color=='#f4e7ce' or d.color=='#dc424b' or d.color=='#8c303b' ) then
   cnt=cnt+1;local inside=false
   for _,q in ipairs(f.weeklyBoss.zones)do
    if d.x>=q.left and d.y>=q.top and d.x+d.w<=q.right+.001 and d.y+d.h<=q.bottom+.001 then inside=true end
   end
   assert(inside,'attack thread outside visible bounds')
   visible[d.color]=(visible[d.color] or 0)+1
  end
 end
 return cnt,visible
end"""


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    p.add_argument("--game-root", type=Path)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    ctx = None
    if a.packed:
        vm, ctx = load_engine(a.packed, a.packed)
        c = ctx.C
        v = (a.packed / "MapleView.lua").read_text(encoding="utf8")
        m = "local workshop,workshopIndex=nil,1"
        assert v.count(m) == 1
        vm.execute(
            v.split(m)[0]
            + "ctx.bind=function(v)s=v end;ctx.fit=fitForeground;ctx.raster=raster;ctx.cold=function() lastWidth,lastBudget,probeIn=640,0,0 end\nend"
        )(ctx)
    else:
        vm, c = runtime()
    empty = vm.table()
    make = vm.eval(SETUP)
    verify = vm.eval(CHECK)
    trace = []
    visible = []
    frames = []
    for id in ["LW01", "LW02", "LW03", "LW04"]:
        for side in [-1, 1]:
            for broken in [0, 1, 2]:
                s, w = make(
                    c,
                    ctx,
                    LEVELS[33]["maple_reference_total_exp_to_reach"],
                    id,
                    side,
                    broken,
                )
                if not w.cast:
                    raise RuntimeError(id)
                cast = w.cast
                ticks = {1}
                for z in cast.zones.values():
                    ticks.update(
                        [
                            max(1, z.at - 60),
                            z.at - 1,
                            z.at,
                            z.at + 6,
                            z.untilTick - 1,
                            z.untilTick,
                        ]
                    )
                while w.cast is not None and w.cast.move.id == id:
                    t = cast.tick
                    trace.append(
                        [
                            id,
                            side,
                            broken,
                            t,
                            s.actors[1].hp,
                            w.primary.hp,
                            [v.hp for v in w.shuttles.values()],
                            w.openUntil,
                            w.cycle,
                            [
                                [z.left, z.right, z.top, z.bottom, z.at, z.untilTick]
                                for z in cast.zones.values()
                            ],
                        ]
                    )
                    cnt, colors = verify(c, s, w)
                    visible.append([id, side, broken, t, cnt, native(colors)])
                    if t in ticks and side == -1 and broken == 0:
                        f = c.frame(s, "sprite" if ctx else "rect", "h48c32")
                        cost = len(f.draws)
                        width = 960
                        if ctx:
                            ctx.cold()
                            runs, width = ctx.fit(f, 5504)
                            im = native_image(runs, width)
                            cost = len(runs)
                        else:
                            im = web_image(f)
                        im.crop((75, 300, 885, 501)).save(a.out / f"{id}-{t}.png")
                        frames.append([id, t, width, cost])
                        strip = vm.eval("""function(frame)
       for i=#frame.draws,1,-1 do local d=frame.draws[i]
        if d.kind=='rect' and (d.color=='#dc424b' or d.color=='#f4e7ce' or d.color=='#8c303b') then table.remove(frame.draws,i) end
       end
      end""")
                        strip(f)
                        without = (
                            native_image(ctx.raster(f, width, width * 9 / 16), width)
                            if ctx
                            else web_image(f)
                        )
                        delta = ImageChops.difference(im, without).convert("L")
                        byzone = []
                        for area in cast.zones.values():
                            if area.at - 60 <= t < area.untilTick:
                                byzone.append(
                                    {
                                        "at": area.at,
                                        "x": area.left,
                                        "visible": sum(
                                            delta.crop(
                                                (
                                                    int(area.left),
                                                    int(area.top),
                                                    int(area.right),
                                                    int(area.bottom),
                                                )
                                            ).histogram()[1:]
                                        ),
                                    }
                                )
                        frames[-1].append(byzone)
                    c.step(s, 1 / 60, empty)
                # Keeping the input path unchanged, break both surviving shuttles and let the core close.
                for v in w.shuttles.values():
                    v.hp = 0
                old = None
                for t in range(900):
                    c.step(s, 1 / 60, empty)
                    phase = bool(w.openUntil)
                    if phase != old:
                        trace.append(
                            [
                                id,
                                side,
                                broken,
                                "open",
                                t,
                                phase,
                                w.cycle,
                                [v.hp for v in w.shuttles.values()],
                            ]
                        )
                        old = phase
                    if t > 1 and not phase:
                        break
                assert w.cycle > 0 and all(v.hp > 0 for v in w.shuttles.values())
    for tag, rows in [("trace", trace), ("colors", visible)]:
        data = json.dumps(rows, separators=(",", ":"), sort_keys=True).encode()
        (a.out / (tag + ".json.gz")).write_bytes(gzip.compress(data, mtime=0))
        if tag == "trace":
            digest = hashlib.sha256(data).hexdigest()
    (a.out / "summary.json").write_text(
        json.dumps(
            dict(
                traceSha256=digest,
                castFrames=len(visible),
                transitionRows=len(trace) - len(visible),
                frames=frames,
                peakExtra=max(r[4] for r in visible),
            ),
            indent=2,
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    main()
