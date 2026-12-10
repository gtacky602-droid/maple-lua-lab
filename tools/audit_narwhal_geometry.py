"""Replay every Narwhal card left/right (and its branches) and compare hit areas with the attack-colour drawing.

Hit areas are recorded where weekly-narwhal.lua tests them:
  band  feet point inside {lo..hi, y-h..y+5} (WV01-WV05, WV08, WV10, WV12 and variants).
        WV01's second window skips |dx|<89 around the goal, leaving two side strips.
        The 5 px below the line only exists above the floor for a platform band.
  shot  |dx|<radius and body overlap: body column +-8 px -> (2*radius-16) x 2*radius box
        (WV09 sword, WV12 beasts, WV12.jellyfish)
Areas are clipped at the walkable floor. The hero is held in place and healed every
tick, so every window and projectile is tested for its whole life. Whenever the held
hero loses HP, the tick must have a recorded area that contains the hero.
The attack colour is the drawing in STRIKE; --legacy instead classifies the
colours used before this audit (active band line and column, projectile sprites).
"""
import argparse
import gzip
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from weekly_hit_display import ROOT, compare, masks, overlay, patched_files, render, summarise, write_json

STRIKE = '#ffb27a'
BLUE, WHITE, VIOLET = '#bfdff8', '#eaf5ff', '#bd9fea'
FLOOR = 480
OUT = ROOT / 'evidence/boss-geometry/narwhal-moves'

PATCHES = {
    'weekly-narwhal.lua': [
        ("    local b=shape(spec,c,i)\n    local group=id=='WV08'",
         "    local b=shape(spec,c,i)\n"
         "    if MAPLE_AUDIT then\n"
         "     if id=='WV01' and i==2 then\n"
         "      MAPLE_AUDIT(c.key,'band',b.lo,b.y-b.h,c.goal-89-b.lo,b.h+5)\n"
         "      MAPLE_AUDIT(c.key,'band',c.goal+89,b.y-b.h,b.hi-c.goal-89,b.h+5)\n"
         "     else MAPLE_AUDIT(c.key,'band',b.lo,b.y-b.h,b.hi-b.lo,b.h+5) end\n"
         "    end\n"
         "    local group=id=='WV08'"),
        ('   else for _,a in ipairs(s.actors) do\n    if a.hp>0 and math.abs(a.x-p.drawX)<p.radius',
         "   else if MAPLE_AUDIT then MAPLE_AUDIT(c.key,'shot',p.drawX-p.radius+8,p.y-p.radius,2*p.radius-16,2*p.radius) end\n"
         '    for _,a in ipairs(s.actors) do\n    if a.hp>0 and math.abs(a.x-p.drawX)<p.radius'),
    ],
}


def ink(draws, camera, legacy):
    out = []
    for d in draws:
        if d.kind != 'rect':
            continue
        x = d.x + camera
        if not legacy:
            if d.color == STRIKE:
                out.append((x, d.y, d.w, d.h))
            continue
        # Colours that meant "active" before this audit: the coloured floor line with its
        # column, and the projectile sprites.
        if d.color in (BLUE, VIOLET) and d.opacity is None and d.h in (4, 14):
            out.append((x, d.y, d.w, d.h))
        elif d.color in (BLUE, VIOLET) and d.opacity == .68 and d.w == 12 and d.h > 3:
            out.append((x, d.y, d.w, d.h))
    return out


def contains(kind, rect, hero):
    x, y, w, h = rect
    hx, hy = hero
    if kind == 'band':
        return x <= hx <= x + w and y <= hy <= y + h
    return hx + 8 > x and hx - 8 < x + w and hy >= y and hy - 70 <= y + h


class Lab:
    def __init__(self):
        from runtime import runtime
        with patched_files(PATCHES):
            self.lua, self.core = runtime()
        self.same = self.lua.eval('function(a,b) return rawequal(a,b) end')
        self.recorded = []
        self.damage_ticks = 0
        self.damage_outside = 0

        def record(key, kind, x, y, w, h):
            self.recorded.append((key, kind, x, y, w, h))
        self.lua.globals().MAPLE_AUDIT = record

    def arena(self, hero_x):
        from experience import LEVELS
        C = self.core
        s = C.new(12)
        C.action(s, 'story_start')
        C.grantExp(s, LEVELS[83]['maple_reference_total_exp_to_reach'], 'quest')
        C.enterStoryNode(s, 'fontaine-hub')
        C.enterStoryNode(s, 'narwhal-star-sea')
        w, spec = C.currentWeeklyBoss(s)
        s.actors[2].hp = 0
        self.park(s, hero_x)
        return s, w, spec

    def park(self, s, x, y=FLOOR):
        a = s.actors[1]
        a.x, a.y, a.vy, a.ground, a.inv, a.hp = x, y, 0, True, 0, a.maxhp
        self.hero = (x, y)

    def tick(self, s):
        a = s.actors[1]
        a.x, a.y = self.hero
        a.vy, a.hp, a.inv = 0, a.maxhp, 0
        self.recorded = []
        self.core.step(s, 1 / 60, self.lua.table())
        if a.hp < a.maxhp:
            self.damage_ticks += 1
            if not any(contains(r[1], r[2:], self.hero) for r in self.recorded):
                self.damage_outside += 1
        a.x, a.y = self.hero
        f = self.core.captureWeeklyScenery(s, 'sprite', 'h48c32')
        return list(self.recorded), list(f.draws.values()), s.camera

    def strike(self, s, x, atk, offset=55):
        a = s.actors[1]
        a.x, a.y, a.dir, a.atk, a.lock = x - offset, FLOOR, 1, atk, 0
        a.cd.normal = 0
        assert self.core.attack(s, a, 'normal')
        a.x, a.y = self.hero

    def cast(self, s, w, spec, key):
        """Start a card from the rotation and replay it to its end."""
        outer = w.stage == 'outer'
        order = spec.outerOrder if outer else spec.innerOrder
        w['outerIndex' if outer else 'innerIndex'] = list(order.values()).index(key) + 1
        w.rest = 0
        return self.follow(s, w, key)

    def follow(self, s, w, key, eye_hits=False):
        out = self.tick(s)
        c = w.cast
        assert c and c.key == key, key
        ticks = [(c.t,) + out]
        while self.same(w.cast, c):
            if eye_hits and w.special and w.special.hp > 0 and c.t % 12 == 0:
                self.strike(s, w.special.x, 9)
            out = self.tick(s)
            ticks.append((c.t,) + out)
        return ticks, c

    def stage(self, s, w, name):
        ticks = []
        while w.stage == name:
            t = w.stageTick
            out = self.tick(s)
            ticks.append((t + 1,) + out)
        return ticks

    def swallow(self, s, w, spec):
        w.h, w.queued = 100, True
        self.tick(s)
        assert w.stage == 'swallow'
        ticks = self.stage(s, w, 'swallow')
        assert w.stage == 'inner' and s.story.node == 'narwhal-inner-echo'
        return ticks

    def variant(self, s, w, spec, key):
        """WV11 with the kernel left alone: at t420 the queued WV12 variant starts."""
        w.variant = list(spec.variants.values()).index(key) + 1
        w.innerIndex, w.rest = 1, 0
        self.tick(s)
        kernel = w.cast
        assert kernel.key == 'WV11'
        idle = []
        while self.same(w.cast, kernel):
            idle.append((kernel.t,) + self.tick(s))
        assert w.cast.key == key and kernel.t == spec.kernel.failure
        ticks = [(0,) + idle.pop()[1:]]
        c = w.cast
        while self.same(w.cast, c):
            out = self.tick(s)
            ticks.append((c.t,) + out)
        return idle, ticks, c


def measure(ticks, legacy, image=None):
    rows = []
    first = None
    for t, recorded, draws, camera in ticks:
        hits = [r[2:] for r in recorded]
        hit, drawn = masks(hits, ink(draws, camera, legacy), FLOOR)
        if not hit.any() and not drawn.any():
            continue
        row = {'tick': t, 'hit': bool(hit.any()), 'drawn': bool(drawn.any()),
               'kinds': sorted({r[1] for r in recorded}), **compare(hit, drawn)}
        rows.append(row)
        if first is None and row['hit']:
            first = (t, hit, drawn, draws, camera)
    if image and first:
        overlay(image.with_name(image.stem + f'-f{first[0]}-mask.png'), first[1], first[2])
        render(image.with_name(image.stem + f'-f{first[0]}-screen.png'), first[3], first[4], first[1])
    return rows


def cases(lab, legacy, outdir):
    results, frames = {}, {}
    totals = {'totalFrames': 0, 'activeFrames': 0}

    def record(name, ticks, presentation=False):
        rows = measure(ticks, legacy, None if legacy or presentation or not name.endswith('-L') else outdir / f'{name}.png')
        totals['totalFrames'] += len(ticks)
        totals['activeFrames'] += sum(r['hit'] for r in rows)
        if presentation:
            summary = {'frames': len(ticks), 'presentationOnly': True,
                       'hitTicks': [r['tick'] for r in rows if r['hit']],
                       'attackColourTicks': [r['tick'] for r in rows if r['drawn']]}
            summary['failedTicks'] = len(summary['hitTicks']) + len(summary['attackColourTicks'])
        else:
            summary = summarise(name, rows, 0)
            summary['frames'] = len(ticks)
            if not summary['hitPeriods']:
                raise AssertionError(f'{name}: no hit area was recorded')
        results[name] = summary
        frames[name] = rows
        print(name, 'failed' if summary['failedTicks'] else 'ok', summary.get('hitPeriods'),
              summary.get('maxUnderPx'), summary.get('maxOverPx'), flush=True)

    for side, x, upper in (('L', 300, 185), ('R', 660, 775)):
        for key in ('WV01', 'WV02', 'WV03', 'WV04', 'WV04.constellation', 'WV05'):
            s, w, spec = lab.arena(x)
            ticks, c = lab.cast(s, w, spec, key)
            assert c.t == spec.moves[key].total
            record(f'{key}-{side}', ticks)
        # WV01 with the hero on each edge of the second window: 88 and 153 px from the goal
        # are safe, 89 and 152 px are hit.
        for distance, expected in ((88, 0), (89, 1), (152, 1), (153, 0)):
            s, w, spec = lab.arena(x)
            w.outerIndex, w.rest = 1, 0
            lab.tick(s)
            c = w.cast
            while c.t < spec.moves.WV01.locks[1]:
                lab.tick(s)
            while c.t < spec.moves.WV01.windows[2][1] - 1:
                lab.tick(s)
            lab.park(s, c.goal + (distance if side == 'R' else -distance))
            before = lab.damage_ticks
            while lab.same(w.cast, c):
                lab.tick(s)
            results.setdefault('edgeProbes', {})[f'WV01-{side}-{distance}'] = lab.damage_ticks - before
            assert lab.damage_ticks - before == expected, (distance, lab.damage_ticks - before)
        # The eye broken by eight normal hits: the counter never fires.
        s, w, spec = lab.arena(x)
        w.outerIndex, w.rest = 2, 0
        ticks, c = lab.follow(s, w, 'WV05', eye_hits=True)
        assert c.successUntil
        record(f'WV05-broken-{side}', ticks, True)
        # Bands aimed at a hero standing on the side platform (y 355).
        s, w, spec = lab.arena(x)
        lab.park(s, upper, 355)
        ticks, c = lab.cast(s, w, spec, 'WV04')
        assert c.points[1].y == 355
        record(f'WV04-upper-{side}', ticks)
        # Swallow, the inner shadow, the kernel left alone, then the return.
        s, w, spec = lab.arena(x)
        record(f'WV07-{side}', lab.swallow(s, w, spec), True)
        for key in ('WV08', 'WV09', 'WV10'):
            ticks, c = lab.cast(s, w, spec, key)
            assert c.t == spec.moves[key].total
            record(f'{key}-{side}', ticks)
        for key in ('WV12', 'WV12.vishap', 'WV12.jellyfish'):
            idle, ticks, c = lab.variant(s, w, spec, key)
            assert c.t == spec.moves[key].total
            assert not any(r[1] for r in idle) and not measure(idle, legacy)
            record(f'{key}-{side}', ticks)
        lab.park(s, upper, 355)
        for key in ('WV10', 'WV12.vishap'):
            if key == 'WV10':
                ticks, c = lab.cast(s, w, spec, key)
            else:
                idle, ticks, c = lab.variant(s, w, spec, key)
            assert c.points[1].y == 355
            record(f'{key}-upper-{side}', ticks)
        lab.park(s, x)
        lab.strike(s, w.shadow.x, 100000)
        assert w.stage == 'expel'
        record(f'WV14-{side}', lab.stage(s, w, 'expel'), True)
        assert w.stage == 'weak'
        record(f'WV15-{side}', lab.stage(s, w, 'weak'), True)
        assert w.stage == 'outer'
    return results, frames, totals


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--legacy', action='store_true', help='classify the colours used before this audit')
    p.add_argument('--out', type=Path, default=OUT)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    lab = Lab()
    results, frames, totals = cases(lab, a.legacy, a.out)
    probes = results.pop('edgeProbes')
    name = 'legacy' if a.legacy else 'results'
    failed = sorted(k for k, v in results.items() if v['failedTicks'])
    failed_frames = sum(v['failedTicks'] for v in results.values())
    write_json(a.out / f'{name}.json', {'fps': 60, 'floorY': FLOOR, 'attackColour': None if a.legacy else STRIKE,
                                        'failed': failed, 'edgeProbeDamageTicks': probes, 'cases': results})
    (a.out / f'{name}-frames.json.gz').write_bytes(
        gzip.compress(json.dumps(frames, separators=(',', ':')).encode(), mtime=0))
    if not a.legacy:
        commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        write_json(a.out / 'stage.json', {
            'stage': {'kind': 'source-lua', 'sourceCommit': commit},
            'geometry': {'cases': len(results), 'failedFrames': failed_frames, **totals,
                         'heroDamageTicks': lab.damage_ticks, 'heroDamageOutsideRecordedArea': lab.damage_outside}})
    print(f'{len(results) - len(failed)}/{len(results)} cases passed, {totals["totalFrames"]} frames, '
          f'{totals["activeFrames"]} with a hit area, {failed_frames} failed, '
          f'hero damage outside a recorded area {lab.damage_outside}/{lab.damage_ticks}')
    return 1 if failed or lab.damage_outside else 0


if __name__ == '__main__':
    sys.exit(main())
