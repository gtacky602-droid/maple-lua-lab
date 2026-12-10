"""Compare the standard Lua, native compositor and actual-control paths for both ice warnings."""

import argparse, gzip, itertools, json
from pathlib import Path
from PIL import Image, ImageDraw, ImageChops
from audit_packed_roar import load_engine
from runtime import native
from experience import LEVELS

POSITIONS = (40, 200, 360, 440, 480, 520, 600, 760, 920)


def paint(runs, width):
    scale = width / 960
    height = width * 9 // 16
    im = Image.new("RGB", (width, height), "#252932")
    d = ImageDraw.Draw(im)
    for r in runs.values():
        x, y, w, h, color = [r[i] for i in range(1, 6)]
        l, t, r, b = [round(z * scale) for z in (x, y, x + w, y + h)]
        if r > l and b > t:
            d.rectangle((l, t, r - 1, b - 1), fill=color[:7])
    return im


def sample(directory, out, stage):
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
    assert s.progression.level == 24
    save = c.checkpoint(s)
    route = vm.execute(Path(__file__).with_suffix(".lua").read_text(encoding="utf8"))
    rows = [
        native(
            route(
                c,
                save,
                move,
                x,
                1 if x < 480 else -1,
                reaction,
                delay,
                policy,
                "line",
                5,
            )
        )
        for move, x, reaction, delay, policy in itertools.product(
            ("WA04", "WA05"),
            POSITIONS,
            (15, 24),
            (0, 15, 30),
            ("still", "walk", "jump", "walk-dodge"),
        )
    ]
    frame = vm.eval("""function(ctx,save,id,x,t,dir)
     local C=ctx.C
     local s=C.restore(save,16);ctx.bindState(s);C.enterStoryNode(s,'andrius-wolf-ring')
     local w,spec=C.currentWeeklyBoss(s)
     w.phase,w.stage,w.index,w.cast='combat','P1',id=='WA04' and 4 or 5,nil
     w.primary.x=480;s.actors[2].hp=0
     local a=s.actors[1];a.x,a.y,a.ground,a.dir=x,480,true,x<480 and 1 or -1
     for n=1,t do C.step(s,1/60,{left=dir<0 and n>24,right=dir>0 and n>24}) end
     local f=C.frame(s,'sprite','h64c32')
     local boxes=0
     for i=#f.draws,1,-1 do local d=f.draws[i];if d.kind=='rect' and d.color=='#74ddff' and d.y==476 and d.h==3 then boxes=boxes+1 end end
     if dir~=0 then return w.cast.finish,w.cast.left,w.cast.right end
     ctx.cold();local full,width=ctx.fit(f,5504)
     for i=#f.draws,1,-1 do local d=f.draws[i];if d.kind=='rect' and d.color=='#74ddff' and d.y==476 and d.h==3 then table.remove(f.draws,i) end end
     return full,ctx.raster(f,width,width*9/16),width,boxes
    end""")
    pictures = []
    targets = []
    panels = {}
    for move in ("WA04", "WA05"):
        cue = next(r["line"] for r in rows if r["id"] == move)
        for x, step in [(x, cue) for x in POSITIONS] + (
            [(520, 24)] if cue != 24 else []
        ):
            f, p, width, boxes = frame(ctx, save, move, x, step, 0)
            before = paint(f, width)
            after = paint(p, width)
            diff = ImageChops.difference(before, after).convert("L")
            px = sum(diff.histogram()[1:])
            assert (px > 0) == (step >= cue) and len(f) <= 5504
            pictures.append(
                dict(
                    move=move,
                    x=x,
                    frame=step,
                    lock=cue,
                    width=width,
                    slots=len(f),
                    rectangles=boxes,
                    changedPixels=px,
                )
            )
            if x == 520:
                panels[(move, step)] = before.resize(
                    (640, 360), Image.Resampling.NEAREST
                ).crop((0, 180, 640, 344))
        for x, dr in itertools.product([300, 660], [-1, 1]):
            finish, left, right = frame(ctx, save, move, x, 55, dr)
            targets.append(
                dict(
                    move=move, x=x, direction=dr, finish=finish, left=left, right=right
                )
            )
    (out / (stage + "-rows.json.gz")).write_bytes(
        gzip.compress(json.dumps(rows, separators=(",", ":")).encode(), mtime=0)
    )
    return rows, pictures, targets, panels


def main():
    p = argparse.ArgumentParser()
    p.add_argument("old", type=Path)
    p.add_argument("new", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    old, oldpixels, oldtargets, oldpanels = sample(args.old, args.out, "parent")
    new, newpixels, newtargets, newpanels = sample(args.new, args.out, "candidate")
    for a, b in zip(old, new):
        if a["route"] == "still":
            assert (a["damage"], a.get("firstDamage")) == (
                b["damage"],
                b.get("firstDamage"),
            )
    reach = {}
    for move, react, lag in itertools.product(["WA04", "WA05"], [15, 24], [0, 15, 30]):
        for stage, rows in [("parent", old), ("candidate", new)]:
            group = [
                r
                for r in rows
                if r["id"] == move and r["reaction"] == react and r["delay"] == lag
            ]
            danger = {
                r["px"] for r in group if r["route"] == "still" and r["damage"] > 0
            }
            safe = {
                r["px"] for r in group if r["route"] != "still" and r["damage"] == 0
            }
            if stage == "candidate":
                assert danger <= safe
            reach["/".join(map(str, (stage, move, react, lag)))] = [
                len(danger & safe),
                len(danger),
            ]
    atlas = Image.new("RGB", (1920, 376), "#202534")
    label = ImageDraw.Draw(atlas)
    for n, (move, oldlock) in enumerate([("WA04", 42), ("WA05", 54)]):
        for col, (source, t, k) in enumerate(
            [
                (oldpanels, 24, "R500"),
                (newpanels, 24, "R501"),
                (oldpanels, oldlock, "R500"),
            ]
        ):
            atlas.paste(source[(move, t)], (640 * col, n * 188 + 22))
            label.text(
                (640 * col + 8, n * 188 + 4), f"{move} / {k} / frame {t}", fill="white"
            )
    atlas.save(args.out / "compositor.png")
    (args.out / "comparison.json").write_text(
        json.dumps(
            dict(
                reach=reach,
                rowsPerStage=len(new),
                parent=oldpixels,
                candidate=newpixels,
                targets={"parent": oldtargets, "candidate": newtargets},
            ),
            indent=2,
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    main()
