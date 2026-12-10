"""Replay the remaining Raiden casts at 60 Hz and compare real hits with the attack drawing.

Hits come from the production ``area``/``deal`` calls (and, for WR15, the real
``inDome`` predicate evaluated at every pixel).  Drawings come from the real
``observe`` draw commands: the reach section (``b.warnings={}`` up to the
post block) and the flower section.  Attack-coloured rectangles are filled
when they enclose an area, exactly as in the raiden-arms audit.
"""

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import audit_boss_reaction_routes as engine
from audit_boss_geometry import compare, overlay, raster
from audit_raiden_arm_geometry import check_enclosure_controls, enclosed_region

ROOT = Path(__file__).resolve().parents[1]
NORMAL = ("WR01", "WR02", "WR03", "WR04", "WR06", "WR07")
SEQUENCE = ("WR09", "WR14", "WR15", "WR16", "WR17")
PRESENTATION = ("WR09", "WR14", "WR16", "WR17")
ACTOR_X = {"L": 160, "R": 800}
# Reach colours.  Purple marks the active floor rim and slash arc, #ebcfff the
# active outline, white the 3-tick slash core.  Pale/blue are previews; the dark
# underlay (#583c8b) belongs to both and is ignored.
ACTIVE = {"#bd9afa", "#ebcfff", "#ffffff"}
WARNING = {"#f4e9ff", "#adbbff"}
SLASH_ACTIVE = "#f4e9ff"  # the WR15 cut that crosses the arena
SLASH_TELL = "#583c8b"  # the same stripes before the cut resolves
DOME = "#b6f6eb"
FLOOR_ROWS = 480  # actor feet never go below the floor (y=480)


def hook(source):
    def once(old, new):
        nonlocal source
        assert source.count(old) == 1, old
        source = source.replace(old, new)

    sig = "local function area(s,w,spec,c,i,b)"
    once(sig, sig + "\n  probeHit[#probeHit+1]={i,b.lo,b.y-b.h,b.hi,b.y+6}")
    sig = "local function deal(s,w,spec,c,i,a,x)"
    once(sig, sig + "\n  probeDeal[#probeDeal+1]=i")
    once("local function finishCast(s,w,spec)", "probeInDome=inDome\n local function finishCast(s,w,spec)")
    once("     c.slashResults={}", "     probeSlash={x=c.location,charged=c.charges==spec.objects.flowerHits}\n     c.slashResults={}")
    once("  b.warnings={}\n", "  b.warnings={}\n  probeWarnStart=#f.draws\n")
    once("  if c and c.posts and c.t<486 then", "  probeWarnEnd=#f.draws\n  if c and c.posts and c.t<486 then")
    once("  if b.flower then\n", "  probeFlowerStart=#f.draws\n  if b.flower then\n")
    return source


def setup(core, x, key=None):
    s = core.new(12)
    core.action(s, "story_start")
    core.grantExp(s, engine.LEVELS[47]["maple_reference_total_exp_to_reach"], "quest")
    core.enterStoryNode(s, "inazuma-town")
    core.enterStoryNode(s, "raiden-thunder-echo-arena")
    w, spec = core.currentWeeklyBoss(s)
    a = s.actors[1]
    s.actors[2].hp = 0
    a.x, a.y, a.vy, a.ground, a.inv = x, 480, 0, True, 0
    w.primary.x = 480
    if key:
        w.weapon = 1 if key in spec.normalOrders[1].values() else 2
        w.rest = 0
        w.normalIndex[w.weapon] = list(spec.normalOrders[w.weapon].values()).index(key) + 1
        engine.step(s)
        assert w.cast.key == key
    else:
        w.omen = spec.omen.max
        w.rest = 0
    return s, w, spec, a


def rows(mask):
    """Exact row-run rectangles, so the common compare/overlay can be reused."""
    out = []
    for y in np.flatnonzero(mask.any(axis=1)):
        line = np.concatenate(([0], mask[y].astype(np.int8), [0]))
        edges = np.flatnonzero(np.diff(line))
        for l, r in zip(edges[::2], edges[1::2]):
            out.append((int(l), int(y), int(r - l), 1))
    return tuple(out)


def hull(rects):
    points = []
    for x, y, w, h in rects:
        points += [(x, y), (x + w, y), (x, y + h), (x + w, y + h)]
    points = sorted(set(points))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in points:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(points):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    # Pixel centres inside (or on) the convex polygon: one half-plane test per edge.
    poly = lower[:-1] + upper[:-1]
    ys, xs = np.mgrid[0:540, 0:960] + .5
    inside = np.ones((540, 960), dtype=bool)
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        inside &= (x1 - x0) * (ys - y0) - (y1 - y0) * (xs - x0) >= 0
    return inside


class Recorder:
    def __init__(self, vm, controller, mask_fn):
        self.vm, self.controller, self.mask_fn = vm, controller, mask_fn

    def frame(self, s, w, spec):
        g = self.vm.globals()
        f = self.vm.table(draws=self.vm.table(), weeklyBoss=self.vm.table())
        self.controller.observe(f, s, w, spec, "rect", "standard")
        draws = [d for d in f.draws.values()]
        ws, we = g.probeWarnStart or 0, g.probeWarnEnd or 0
        fs = g.probeFlowerStart or len(draws)
        reach = [d for d in draws[ws:we] if d.kind == "rect"]
        flower = [d for d in draws[fs:] if d.kind == "rect"]
        cam = s.camera or 0
        act = [(d.x + cam, d.y, d.w, d.h) for d in reach if d.color in ACTIVE]
        warn = [(d.x + cam, d.y, d.w, d.h) for d in reach if d.color in WARNING]
        slash = [d for d in flower if d.w == 23 and d.h == 11]
        slash_active = any(d.color == SLASH_ACTIVE for d in slash)
        dome = [(d.x + cam, d.y, d.w, d.h) for d in flower if d.color == DOME]
        hits = [tuple(v.values()) for v in g.probeHit.values()]
        deals = len(g.probeDeal)
        hit = np.zeros((540, 960), dtype=bool)
        for _, l, t, r, b in hits:
            hit |= raster([(l, t, r - l, b - t)])
        if g.probeSlash is not None:
            slash_hit = np.ones((540, 960), dtype=bool)
            if g.probeSlash.charged:
                slash_hit &= ~self.mask_fn(g.probeInDome, g.probeSlash.x, spec)
            hit |= slash_hit
        draw = enclosed_region(raster(act)) if act else np.zeros((540, 960), dtype=bool)
        if slash_active:
            visible = np.ones((540, 960), dtype=bool)
            if dome:
                visible &= ~hull(dome)
            draw |= visible
        return dict(move=f.weeklyBoss.move, tick=f.weeklyBoss.moveTick, hits=hits, deals=deals,
                    slash=g.probeSlash is not None, hit=hit, draw=draw, warning=bool(warn or any(d.color == SLASH_TELL for d in slash)))


def reset(vm):
    g = vm.globals()
    g.probeHit, g.probeDeal = vm.table(), vm.table()
    g.probeSlash = None
    g.probeWarnStart = g.probeWarnEnd = g.probeFlowerStart = None


def periods(ticks):
    out = []
    for t in ticks:
        if out and out[-1][1] == t - 1:
            out[-1][1] = t
        else:
            out.append([t, t])
    return out


def summarise(case, frames, out, args, presentation=False, allow_no_hit=False):
    hit_ticks = [f["tick"] for f in frames if f["hit"].any() or f["deals"]]
    draw_ticks = [f["tick"] for f in frames if f["draw"].any()]
    warn_ticks = [f["tick"] for f in frames if f["warning"]]
    if presentation:
        failed = sorted(set(hit_ticks) | set(draw_ticks) | {f["tick"] for f in frames if f["deals"]})
        return {"frames": len(frames), "presentationOnly": True, "failedTicks": failed,
                "hitPeriods": periods(hit_ticks), "activeDrawingPeriods": periods(draw_ticks),
                "areaCalls": sum(len(f["hits"]) for f in frames), "dealCalls": sum(f["deals"] for f in frames),
                "warningPeriods": periods(warn_ticks), "overlay": None}
    failed, worst, worst_key = [], None, (-1, -1)
    timing = 0
    stats = dict(maxUnderPx=0.0, maxOverPx=0.0, maxUnderAreaPx=0, maxOverAreaPx=0)
    for f in frames:
        hit, draw = f["hit"].any(), f["draw"].any()
        if not (hit or draw):
            continue
        bottom = FLOOR_ROWS if f["slash"] else 540
        m = compare(rows(f["hit"]), rows(f["draw"]), bottom)
        temporal = hit != draw
        timing += temporal
        dist = [m["invisible_max_distance_px"], m["visual_only_max_distance_px"]]
        if temporal or any(d is None or d > args.max_distance for d in dist):
            failed.append(f["tick"])
        for key, name in (("maxUnderPx", "invisible_max_distance_px"), ("maxOverPx", "visual_only_max_distance_px")):
            value = m[name]
            stats[key] = None if value is None or stats[key] is None else max(stats[key], value)
        stats["maxUnderAreaPx"] = max(stats["maxUnderAreaPx"], m["invisible_area_px"])
        stats["maxOverAreaPx"] = max(stats["maxOverAreaPx"], m["visual_only_area_px"])
        key = (int(temporal), m["invisible_area_px"] + m["visual_only_area_px"])
        if key > worst_key:
            worst_key, worst = key, f
    if not hit_ticks:
        if not allow_no_hit:
            raise ValueError(f"{case} submitted no collision")
        # A branch that cancels every hit: it must not show the attack colour either.
        return {"frames": len(frames), "noHit": True, "failedTicks": failed, "hitPeriods": [],
                "activeDrawingPeriods": periods(draw_ticks), "warningPeriods": periods(warn_ticks),
                "firstWarning": warn_ticks[0] if warn_ticks else None, "timingErrorFrames": timing,
                "overlay": None, **stats}
    name = f"{case}-f{worst['tick']}.png"
    overlay(out / name, rows(worst["hit"]), rows(worst["draw"]), FLOOR_ROWS if worst["slash"] else 540)
    return {"frames": len(frames), "failedTicks": failed, "hitPeriods": periods(hit_ticks),
            "activeDrawingPeriods": periods(draw_ticks), "warningPeriods": periods(warn_ticks),
            "firstWarning": warn_ticks[0] if warn_ticks else None, "timingErrorFrames": timing,
            "worstFrame": worst["tick"], "overlay": name, **stats}


def run_normal(vm, core, controller, rec, key, side, branch, args):
    s, w, spec, a = setup(core, ACTOR_X[side], key)
    c = w.cast
    frames = []
    for t in range(c.move.total):
        reset(vm)
        if t:
            s.t += 1 / 60
            controller.finish(s, w, spec, 1 / 60)
        if branch and t == branch[1]:
            pick = [o for o in w.objects.values() if o.kind == "shade" and o.hp > 0 and
                    (o.index == c.correct) == (branch[0] == "correct")][0]
            pick.onCastContact(s, vm.table(id=1, key="probe"), pick)
        if w.cast is None or w.cast.key != key or w.cast.t != t:
            # The cast ended (a correct WR06 choice ends it after the short down).
            assert t == c.move.total or (branch and branch[0] == "correct"), (key, t)
            break
        f = rec.frame(s, w, spec)
        f["tick"] = t
        frames.append(f)
    return frames


def run_sequence(vm, core, controller, rec, side, charged):
    s, w, spec, a = setup(core, ACTOR_X[side])
    seen = {k: [] for k in SEQUENCE}
    primed = False
    charged_at = None
    for t in range(4000):
        reset(vm)
        if t:
            s.t += 1 / 60
            controller.finish(s, w, spec, 1 / 60)
        if w.stage == "armored" and not w.cast and not primed:
            w.sinceFlower = spec.armor.firstFlowerAfter
            primed = True
        c = w.cast
        if charged and c and c.id == "WR14" and c.flower and charged_at is None:
            c.flower.onCastContact(s, vm.table(id=1, key="probe"), c.flower, None, None, "electro")
            charged_at = c.t
            assert c.charges == spec.objects.flowerHits
        if primed and not c and w.stage == "armored" and seen["WR15"]:
            w.armor = 0  # proceed to the collapse after the flower trial
        f = rec.frame(s, w, spec)
        if f["move"] in seen:
            seen[f["move"]].append(f)
        if seen["WR17"] and w.stage == "normal":
            break
    for k in SEQUENCE:
        assert seen[k], k
    return seen, charged_at


def dome_mask(vm):
    raster_fn = vm.eval("""function(inDome,x,spec)
      local out={};local a={hp=1}
      for py=0,539 do for px=0,959 do a.x=px+.5;a.y=py+.5
        if inDome(a,x,spec) then out[#out+1]=py*960+px end end end
      return out end""")
    cache = {}

    def mask(fn, x, spec):
        if x not in cache:
            m = np.zeros(540 * 960, dtype=bool)
            m[list(raster_fn(fn, x, spec).values())] = True
            cache[x] = m.reshape(540, 960)
        return cache[x]
    return mask


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--ref", help="read weekly-raiden.lua from this Git revision")
    p.add_argument("--max-distance", type=float, default=8.0)
    p.add_argument("--only", nargs="+", help="quick partial run (results are not written)")
    a = p.parse_args()
    check_enclosure_controls()
    a.out.mkdir(parents=True, exist_ok=True)
    src = (subprocess.check_output(["git", "show", f"{a.ref}:weekly-raiden.lua"], cwd=ROOT).decode("utf8")
           if a.ref else (ROOT / "weekly-raiden.lua").read_text(encoding="utf8"))
    vm, core = engine.L, engine.C
    private = vm.eval("function(C)return setmetatable({},{__index=C})end")(core)
    damage_calls = []
    real_damage = core.damageActor
    private.damageActor = lambda *args: damage_calls.append(1) or real_damage(*args)
    controller = vm.execute(hook(src))(private)
    rec = Recorder(vm, controller, dome_mask(vm))
    cases = {}
    for side in ("L", "R"):
        for key in NORMAL:
            if a.only and key not in a.only:
                continue
            branches = [None]
            if key == "WR06":
                branches = [None, ("wrong", 150), ("correct", 150), ("correct", 250)]
            for branch in branches:
                name = f"{key}-{side}" + (f"-{branch[0]}{branch[1]}" if branch else "")
                cases[name] = summarise(name, run_normal(vm, core, controller, rec, key, side, branch, a), a.out, a,
                                        allow_no_hit=bool(branch and branch[0] == "correct"))
                if branch:
                    cases[name]["branch"] = {"choice": branch[0], "atTick": branch[1]}
        for charged in (True, False):
            if a.only and not set(a.only) & set(SEQUENCE):
                continue
            seen, at = run_sequence(vm, core, controller, rec, side, charged)
            tag = "charged" if charged else "uncharged"
            for k in SEQUENCE:
                if k in ("WR14", "WR15"):
                    name = f"{k}-{side}-{tag}"
                elif charged:
                    name = f"{k}-{side}"
                else:
                    continue
                cases[name] = summarise(name, seen[k], a.out, a, presentation=k in PRESENTATION)
                if k in ("WR14", "WR15"):
                    cases[name]["branch"] = {"flowerCharged": charged, "chargedAtWR14Tick": at}
    for name, c in cases.items():
        print(name, c["frames"], "fail", len(c["failedTicks"]), c["failedTicks"][:6], "hit", c["hitPeriods"],
              "draw", c["activeDrawingPeriods"], "under", c.get("maxUnderPx"), "over", c.get("maxOverPx"),
              "timing", c.get("timingErrorFrames"), "warn", c["warningPeriods"][:4])
    if a.only:
        return 0
    total = sum(c["frames"] for c in cases.values())
    active = sum(sum(e - s + 1 for s, e in c["hitPeriods"]) for c in cases.values())
    failed = sum(len(c["failedTicks"]) for c in cases.values())
    (a.out / "results.json").write_text(json.dumps({"cases": cases}, indent=2, ensure_ascii=False, default=lambda o: o.item()) + "\n", encoding="utf8")
    sha = subprocess.check_output(["git", "rev-parse", a.ref or "HEAD"], cwd=ROOT).decode().strip()
    stage = {"stage": {"kind": "source-lua", "sourceCommit": sha,
                       "sourceDirty": not a.ref and bool(subprocess.check_output(["git", "status", "--short", "weekly-raiden.lua"], cwd=ROOT).strip())},
             "geometry": {"cases": len(cases), "failedFrames": failed, "totalFrames": total, "activeFrames": active,
                          "damageActorCalls": len(damage_calls)}}
    (a.out / "stage.json").write_text(json.dumps(stage, indent=2) + "\n", encoding="utf8")
    print(f"{sum(not c['failedTicks'] for c in cases.values())}/{len(cases)} cases passed; "
          f"frames {total}, hit frames {active}, failed frames {failed}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
