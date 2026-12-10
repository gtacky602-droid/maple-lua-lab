"""Exercise FK01's visible warning, floor boundaries and real movement in the Web VM."""
import argparse
import json
import sys
import subprocess
from pathlib import Path
from unittest.mock import patch
from contextlib import nullcontext

parser=argparse.ArgumentParser()
parser.add_argument("out",type=Path)
parser.add_argument("--p2-root",type=Path)
parser.add_argument("--proposal",type=Path)
parser.add_argument("--packed-module",type=Path)
parser.add_argument("--old-ref")
parser.add_argument("--gil",type=Path)
parser.add_argument("--image",type=Path)
parser.add_argument("--foreground-only", action="store_true",
                    help="Write fitted foreground stats to out for an archived build (skip route tests)")
args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
game=(args.p2_root or root).resolve()
sys.path.insert(0,str(game))
from runtime import runtime
from experience import LEVELS
if args.p2_root:
    import p2_web_trial
    proposal=next(r for r in json.loads(args.proposal.read_bytes())["stygian_bosses"] if r["id"]=="farka:hard")
    original=p2_web_trial.read_proposals
    p2_web_trial.read_proposals=lambda path:{**original(path),"stygian":proposal}
# Only the three files under review are mounted in the external opt-in P2 test VM.
read=Path.read_text
def candidate(path,*a,**kw):
    if path.parent==game and path.name in ("stygian-farka.lua","stygian-farka-view.lua","stygian-farka-moves.lua"):
        if args.old_ref:
            return subprocess.check_output(["git","show",args.old_ref+":"+path.name],cwd=root).decode()
        if args.packed_module:
            marker='modules["stygian-farka-moves"]=function()'
            module=args.packed_module.read_bytes().decode().replace("\r\n","\n")
            body=(marker+module.split(marker,1)[1]).rstrip()
            assert body.endswith("\nend\nend")
            return f'local modules={{}}\n{body[:-3]}\nreturn modules["{path.stem}"]()'
        path=root/path.name
    return read(path,*a,**kw)
with patch.object(Path,"read_text",candidate) if args.p2_root or args.packed_module or args.old_ref else nullcontext():
    if (args.image or args.foreground_only) and not args.gil:
        parser.error("--image and --foreground-only require --gil")
    if args.gil:
        from audit_capitano_close_timing import packed_runtime
        ctx,lua=packed_runtime(args.gil,args.gil.parent,args.gil.stem)
        core=ctx.C
    else:
        lua,core=runtime(p2_trial=True) if args.p2_root else runtime()
keys=[lua.table(),lua.table(left=True),lua.table(right=True)]
def step(s,d=0):
    core.step(s,1/60,keys[d])
def start_case(x, bx):
    s=core.new(12)
    core.action(s,"story_start")
    core.grantExp(s,LEVELS[41]["maple_reference_total_exp_to_reach"],"quest")
    core.enterStoryNode(s,"mond-town")
    core.action(s,"story_accept:stygian-farka-commission")
    core.enterStoryNode(s,"mond-stygian-dual-court")
    core.action(s,"stygian_start:farka:hard:troupe")
    r=s.endgameRun
    assert r and r.boss.hp==(259700 if args.p2_root else 1880)
    a=s.actors[1]
    a.x=x
    r.boss.x=bx
    return s, r, a

def capture_foreground(s, a, tick, stats):
    from PIL import Image,ImageDraw
    from measure_canopy_native_cleanup import to_image
    f=core.frame(s,"sprite","h48c32")
    runs, width = ctx.fitForeground(f, 5504)
    front = to_image(runs, width)
    if stats is not None:
        from collections import Counter
        alpha_counts = Counter()
        for index in range(1, len(runs) + 1):
            color = runs[index][5]
            alpha_counts[int(color[7:9], 16) if len(color) == 9 else 255] += 1
        foot_x, foot_y = round(a.x - s.camera), round(a.y)
        box = (foot_x - 13, foot_y - 37, foot_x + 14, foot_y)
        actor = front.crop(box)
        warning_pixels = sum(n for n, rgba in actor.getcolors(999) if rgba == (136, 89, 34, 255))
        stats.append(dict(tick=tick, width=width, runs=len(runs), alphas=alpha_counts,
                          actorBox=box, actorRegionColors=len(actor.getcolors(999)),
                          solidWarningPixels=warning_pixels))
    if args.image:
        cropped = front.crop((270, 270, 720, 505))
        sheet = Image.open(args.image).copy() if tick != 30 else Image.new("RGB", (900, 510), "#20212b")
        x0 = 0 if tick in (30, 99) else 450
        y0 = 0 if tick in (30, 31) else 255
        sheet.paste(cropped, (x0, y0 + 20), cropped.getchannel("A"))
        ImageDraw.Draw(sheet).text((x0 + 4, y0 + 2), f"{args.gil.stem} / tick {tick}", fill="white")
        sheet.save(args.image)


if args.image or args.foreground_only:
    s, _, a = start_case(572, 618)
    stats = [] if args.foreground_only else None
    for tick in range(148):
        if tick in (30, 31, 99, 147):
            capture_foreground(s, a, tick, stats)
        step(s)
    if args.foreground_only:
        from hashlib import sha256
        result = {"gilSha256": sha256(args.gil.read_bytes()).hexdigest(), "frames": stats}
        args.out.parent.mkdir(exist_ok=True, parents=True)
        args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
        sys.exit(0)


def route(x,bx,react,delay,walk,mode):
    s, r, a = start_case(x, bx)
    if mode=="repeat":
        # The previous FK06 is non-damaging; run its full motion and normal rest.
        r.phase,r.index,r.rest="ready",3,0
    source=None
    safe=None
    hits=[]
    windows=[]
    hp=a.hp
    tick=0
    while tick<450:
        if not source and (r.slashPreview or (args.old_ref and r.cast and r.cast.key=="FK01")):
            v=core.frame(s,"sprite","h48c32").endgameRun
            g=v.slashPreview or v.areas[1]
            assert g and "五連撃" in v.hint
            assert any(z.kind=="rect" and z.color=="#885922" and abs(z.x-(g.left-s.camera))<0.001 and abs(z.w-(g.right-g.left))<0.001 for z in core.frame(s,"sprite","h48c32").draws.values())
            if not args.old_ref:
                assert not any(z.kind=="rect" and z.color=="#885922" and z.w>30 and z.h>30 for z in core.frame(s,"sprite","h48c32").draws.values())
            source=tick
            left,right=g.left-9,g.right+9
            # Farka's drawn arena is x40..920. Prefer an exit on this floor.
            opts=[(abs(a.x-target),direction,target) for target,direction in ((left-1,1),(right+1,2)) if 40<=target<=920]
            distance,direction,target=min(opts)
            at=a.x
        if source and safe is None and (a.x<left or a.x>right):
            safe=tick
        d=direction if source and walk and tick>=source+react+delay and left<=a.x<=right else 0
        step(s,d)
        tick+=1
        c=r.cast
        if c and c.key=="FK01":
            if c.t==0 and source is not None:
                v=core.frame(s,"sprite","h48c32").endgameRun
                assert abs(v.areas[1].left-(left+9))<1e-5 and abs(v.areas[1].right-(right-9))<1e-5
            if any(w[1]==c.t for w in c.card.active_windows.values()): windows.append(tick)
            if c.t==48: impact=tick
            if c.t==138:break
        if a.hp<hp: hits.append((tick,hp-a.hp))
        hp=a.hp
    assert source is not None and tick<450
    return dict(mode=mode,start=x,bossStart=bx,atWarning=at,warning=source,firstImpact=impact,activeWindows=windows,bounds=[left+9,right-9],exit=target,distance=distance,
                reaction=react,delay=delay,walk=walk,delivered=source+react+delay if walk else None,safe=safe,spare=impact-safe if safe is not None else None,hits=hits)
cases=[(278,618),(572,618),(388,342),(480,540),(480,420),(452,550),(508,410),(64,180),(896,780),(42,180),(918,780),(480,680),(480,280),(40,260),(920,700),(40,280),(920,680),(45,272),(915,688),(40,220),(920,740),(20,220),(940,740),(30,220),(930,740)]
# Observe the physical walking limits while on the encounter floor, before the first cast.
floor_ends=[]
for start,direction in [(40,1),(920,2)]:
    s=core.new(12)
    core.action(s,"story_start")
    core.grantExp(s,LEVELS[41]["maple_reference_total_exp_to_reach"],"quest")
    core.enterStoryNode(s,"mond-town")
    core.action(s,"story_accept:stygian-farka-commission")
    core.enterStoryNode(s,"mond-stygian-dual-court")
    core.action(s,"stygian_start:farka:hard:troupe")
    s.actors[1].x=start
    for _ in range(25):step(s,direction)
    floor_ends.append(s.actors[1].x)
    assert s.actors[1].ground
assert floor_ends==[20,940],floor_ends
rows=[route(x,b,r,d,w,m) for x,b in cases for m in ("first","repeat") for r,d,w in ([(0,0,False)] if args.old_ref else [(0,0,False),(15,0,True),(15,15,True),(15,30,True),(24,0,True),(24,15,True),(24,30,True)])]
args.out.parent.mkdir(exist_ok=True,parents=True)
args.out.write_text(json.dumps(rows,separators=(",",":"))+"\n",encoding="utf8")
assert all(not row["hits"] for row in rows if row["walk"]), [r for r in rows if r["walk"] and r["hits"]]
if not args.old_ref: assert all(row["firstImpact"]-row["warning"]>=54 for row in rows)
print(len(rows),[(i["mode"],i["start"],i["spare"],i["hits"]) for i in rows if i["walk"] and i["hits"]][:12])
