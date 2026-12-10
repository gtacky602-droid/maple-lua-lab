"""Replay Primal Fire WG01-WG13, WG16 and WG17 left/right (and their branches) and compare hit areas with the drawing.

Hit areas are recorded where weekly-primal-fire.lua tests them:
  band    feet point inside {lo..hi, y-h..y+4}: every zone of an active window
  shot    the orb zone sits .57U below the orb, so around the orb it is the body
          centre (feet - .57U) inside {x-r..x+r, y-r..y+r+4}; tested before the orb moves
  ground  feet point inside the patch {lo..hi, y-16..y+4}, every tick the patch exists
          (a hero is hit at most once per 90 ticks)
Areas are clipped at the walkable floor. The hero is held in place and healed every
tick. Whenever the held hero is damaged, the tick must have a recorded area of that
kind containing the hero.
Attack drawing: the active zone outline (zone colour at opacity 1 with the pale top
line), the attack-colour box of an orb and the ground patch. --legacy classifies the
orb sprite instead of its box (the drawing before this audit).
WG14 and WG15 are measured by tools/audit_primal_trials.py.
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
EMBER, VIOLET, PALE = '#ffc17d', '#bd9aff', '#f5eaff'
GROUND = ('#613da0', '#a74c34')
FLOOR = 480
U = 88
OUT = ROOT / 'evidence/boss-geometry/primal-fire-moves'

PATCHES = {
    'weekly-primal-fire.lua': [
        ('    strike(s,w,spec,shape(w,spec,c,i),c.seen[i],amount,k)\n',
         "    if MAPLE_AUDIT then for _,z in ipairs(shape(w,spec,c,i)) do MAPLE_AUDIT(k,'band',z.lo,z.y-z.h,z.hi-z.lo,z.h+4) end end\n"
         '    strike(s,w,spec,shape(w,spec,c,i),c.seen[i],amount,k)\n'),
        ('    strike(s,w,spec,{z},p.seen,spec.damage.orb,c.key)\n',
         "    if MAPLE_AUDIT then MAPLE_AUDIT(c.key,'shot',z.lo,z.y-z.h-.57*U,z.hi-z.lo,z.h+4) end\n"
         '    strike(s,w,spec,{z},p.seen,spec.damage.orb,c.key)\n'),
        ('  for _,a in ipairs(s.actors) do\n   local d=state(w,a)\n   if w.clock>=d.floorAt+spec.ground.gap then\n',
         "  if MAPLE_AUDIT then for _,g in ipairs(w.ground) do MAPLE_AUDIT('WG18','ground',g.lo,g.y-g.h,g.hi-g.lo,g.h+4) end end\n"
         '  for _,a in ipairs(s.actors) do\n   local d=state(w,a)\n   if w.clock>=d.floorAt+spec.ground.gap then\n'),
        ('  if actual<=0 then return end\n  if erosion then recordErosion',
         '  if actual<=0 then return end\n  if MAPLE_AUDIT_DAMAGE then MAPLE_AUDIT_DAMAGE(tag) end\n  if erosion then recordErosion'),
    ],
}


def ink(draws, camera, legacy):
    out = []
    for d in draws:
        if d.kind != 'rect':
            continue
        rect = (d.x + camera, d.y, d.w, d.h)
        if d.color in GROUND and d.opacity == .76:
            out.append(rect)
        elif d.opacity is not None and d.opacity == 1 and (d.color in (EMBER, VIOLET) or d.color == PALE and d.h == 2):
            out.append(rect)
        elif legacy:
            if d.color in (EMBER, VIOLET) and d.opacity is None and d.h == 14:
                out.append(rect)
        elif d.color == STRIKE:
            out.append(rect)
    return out


def contains(kind, rect, hero):
    x, y, w, h = rect
    hx, hy = hero
    if kind == 'shot':
        hy -= .57 * U
    return x <= hx <= x + w and y <= hy <= y + h


class Lab:
    def __init__(self):
        from runtime import runtime
        with patched_files(PATCHES):
            self.lua, self.core = runtime()
        self.same = self.lua.eval('function(a,b) return rawequal(a,b) end')
        self.count = self.lua.eval('function(t) return #t end')
        self.recorded = []
        self.damaged = []
        self.damage_events = 0
        self.damage_outside = 0

        def record(key, kind, x, y, w, h):
            self.recorded.append((key, kind, x, y, w, h))

        def damaged(tag):
            self.damaged.append(tag)
        self.lua.globals().MAPLE_AUDIT = record
        self.lua.globals().MAPLE_AUDIT_DAMAGE = damaged

    def arena(self, hero_x):
        from experience import LEVELS
        C = self.core
        s = C.new(12)
        C.action(s, 'story_start')
        C.grantExp(s, LEVELS[103]['maple_reference_total_exp_to_reach'], 'quest')
        C.enterStoryNode(s, 'natlan-hub')
        C.enterStoryNode(s, 'primal-fire-sundered-forge')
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
        a.vy, a.hp, a.inv, a.ground = 0, a.maxhp, 0, True
        self.recorded, self.damaged = [], []
        self.core.step(s, 1 / 60, self.lua.table())
        for tag in self.damaged:
            kinds = ('ground',) if tag == 'WG18:ground' else ('band', 'shot')
            self.damage_events += 1
            if not any(r[1] in kinds and contains(r[1], r[2:], self.hero) for r in self.recorded):
                self.damage_outside += 1
        a.x, a.y = self.hero
        f = self.core.captureWeeklyScenery(s, 'sprite', 'h48c32')
        return list(self.recorded), list(f.draws.values()), s.camera

    def strike(self, s, x):
        a = s.actors[1]
        a.x, a.y, a.dir, a.atk, a.lock = x - 75, FLOOR, 1, 4, 0
        a.cd.normal = 0
        assert self.core.attack(s, a, 'normal')
        a.x, a.y = self.hero

    def begin(self, s, w, spec, key):
        order = spec.first if w.form == 1 else spec.second
        w.index = list(order.values()).index(key) + 1
        w.rest, w.cast = 0, None
        out = self.tick(s)
        assert w.cast and w.cast.key == key, key
        return [(0,) + out]

    def follow(self, s, w, spec, ticks, smash=False):
        """Replay the current card to its end, then idle until its ground patches are gone."""
        c = w.cast
        while self.same(w.cast, c):
            if smash and c.t >= spec.gate.opens + 12 and c.t % 30 == 0:
                for o in w.objects.values():
                    if o.hp > 0:
                        o.hp = 1
                        self.strike(s, o.x)
                        break
            ticks.append((len(ticks),) + self.tick(s))
        following = w.cast.key if w.cast else None
        return c, following

    def settle(self, s, w, ticks):
        w.cast, w.rest = None, 10 ** 6
        for o in list(w.objects.values()):
            o.hp = 0
        while self.count(w.ground) > 0:
            ticks.append((len(ticks),) + self.tick(s))
        # One more tick: the display of the last tested patch must be gone as well.
        ticks.append((len(ticks),) + self.tick(s))

    def card(self, s, w, spec, key, smash=False):
        ticks = self.begin(s, w, spec, key)
        c, following = self.follow(s, w, spec, ticks, smash)
        return ticks, c, following


def measure(ticks, legacy, image=None):
    rows = []
    first = None
    for t, recorded, draws, camera in ticks:
        hit, drawn = masks([r[2:] for r in recorded], ink(draws, camera, legacy), FLOOR)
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
            summary['kinds'] = sorted({k for r in rows for k in r['kinds']})
            if not summary['hitPeriods']:
                raise AssertionError(f'{name}: no hit area was recorded')
        results[name] = summary
        frames[name] = rows
        print(name, 'failed' if summary['failedTicks'] else 'ok', summary.get('hitPeriods'),
              summary.get('maxUnderPx'), summary.get('maxOverPx'), flush=True)

    def play(s, w, spec, key, name, side):
        ticks, c, _ = lab.card(s, w, spec, key)
        assert c.t == spec.moves[key].total, key
        lab.settle(s, w, ticks)
        record(f'{name}-{side}', ticks)

    for side, x, cut_x in (('L', 300, 400), ('R', 780, 800)):
        # First form on the whole floor.
        for key in ('WG01', 'WG02', 'WG03', 'WG04', 'WG07'):
            s, w, spec = lab.arena(x)
            play(s, w, spec, key, key, side)
        # WG05: the barrier left alone (three waves, then the large orb) and broken (-> WG17).
        s, w, spec = lab.arena(x)
        ticks, c, following = lab.card(s, w, spec, 'WG05')
        assert following is None and c.trial.outcome == 'expired'
        record(f'WG05-expired-{side}', ticks)
        s, w, spec = lab.arena(x)
        ticks, c, following = lab.card(s, w, spec, 'WG05', smash=True)
        assert following == 'WG17' and c.t < spec.moves.WG05.windows[1][1]
        record(f'WG05-broken-{side}', ticks, True)
        ticks = [(0,) + lab.tick(s)]
        c, following = lab.follow(s, w, spec, ticks)
        assert c.key == 'WG17' and c.t == spec.moves.WG17.total
        record(f'WG17-{side}', ticks, True)
        # WG06: the buds left alone (three volleys -> WG07) and all broken (-> WG17).
        s, w, spec = lab.arena(x)
        ticks, c, following = lab.card(s, w, spec, 'WG06')
        assert following == 'WG07'
        record(f'WG06-expired-{side}', ticks)
        s, w, spec = lab.arena(x)
        ticks, c, following = lab.card(s, w, spec, 'WG06', smash=True)
        assert following == 'WG17' and c.t < 180
        record(f'WG06-broken-{side}', ticks, True)
        # WG08 at 75 % HP, then the first floor cut (WG09) and the second form on that floor.
        s, w, spec = lab.arena(x)
        w.primary.hp = spec.hp * .7
        w.rest = 0
        ticks = [(0,) + lab.tick(s)]
        assert w.cast.key == 'WG08'
        c, _ = lab.follow(s, w, spec, ticks)
        assert c.t == spec.moves.WG08.total and w.form == 2
        record(f'WG08-{side}', ticks)

        def cut(name):
            w.rest = 0
            ticks = [(0,) + lab.tick(s)]
            assert w.cast.key == 'WG09', w.cast.key
            before = w.left
            c, _ = lab.follow(s, w, spec, ticks)
            assert w.left == before + spec.arena.cutStep
            record(name, ticks)
        cut(f'WG09-{side}')
        for key in ('WG10', 'WG11', 'WG12', 'WG13'):
            play(s, w, spec, key, key, side)
        # WG16: the gate left alone (-> WG15, measured elsewhere) and broken (-> WG17).
        ticks, c, following = lab.card(s, w, spec, 'WG16')
        assert following == 'WG15'
        record(f'WG16-expired-{side}', ticks, True)
        ticks = []
        lab.settle(s, w, ticks)
        ticks, c, following = lab.card(s, w, spec, 'WG16', smash=True)
        assert following == 'WG17'
        record(f'WG16-broken-{side}', ticks, True)
        ticks = []
        lab.settle(s, w, ticks)
        # Two more cuts (floor from x304), then the second form again.
        lab.park(s, cut_x)
        for n in (2, 3):
            w.cutPending = True
            cut(f'WG09-cut{n}-{side}')
        assert w.cuts == 3
        for key in ('WG10', 'WG11', 'WG12', 'WG13', 'WG07'):
            play(s, w, spec, key, f'{key}-cut3', side)
    return results, frames, totals


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--legacy', action='store_true', help='classify the orb sprite instead of the attack-colour box')
    p.add_argument('--out', type=Path, default=OUT)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    lab = Lab()
    results, frames, totals = cases(lab, a.legacy, a.out)
    name = 'legacy' if a.legacy else 'results'
    failed = sorted(k for k, v in results.items() if v['failedTicks'])
    failed_frames = sum(v['failedTicks'] for v in results.values())
    write_json(a.out / f'{name}.json', {'fps': 60, 'floorY': FLOOR, 'attackColour': None if a.legacy else STRIKE,
                                        'failed': failed, 'cases': results})
    (a.out / f'{name}-frames.json.gz').write_bytes(
        gzip.compress(json.dumps(frames, separators=(',', ':')).encode(), mtime=0))
    if not a.legacy:
        commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        write_json(a.out / 'stage.json', {
            'stage': {'kind': 'source-lua', 'sourceCommit': commit},
            'geometry': {'cases': len(results), 'failedFrames': failed_frames, **totals,
                         'heroDamageEvents': lab.damage_events, 'heroDamageOutsideRecordedArea': lab.damage_outside}})
    print(f'{len(results) - len(failed)}/{len(results)} cases passed, {totals["totalFrames"]} frames, '
          f'{totals["activeFrames"]} with a hit area, {failed_frames} failed, '
          f'hero damage outside a recorded area {lab.damage_outside}/{lab.damage_events}')
    return 1 if failed or lab.damage_outside else 0


if __name__ == '__main__':
    sys.exit(main())
