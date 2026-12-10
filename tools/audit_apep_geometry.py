"""Replay every Apep card left/right (and its branches) and compare hit areas with the attack-colour drawing.

Hit areas are recorded where weekly-apep.lua / weekly-apep-defense.lua test them:
  band   feet point inside {lo..hi, y-h..y+5} (WP01-WP04, WP15, WP01_PRIME, WP02_SHORT)
         the 5 px below the line only exists above the floor for a platform cast
  shot   |dx|<21 and body overlap: body column +-8 px -> 26 x 28 box (WP14)
  strike feet within +-76 px and at most 76 px above the floor (WP07, WP09, WP12)
  spore  |dx|<=15 and body overlap: body column +-8 px -> 14 x 28 box (WP07_RANGED)
  field  WP17: everybody except a body (+-8 px, 72 px tall) inside a dome box. The model is
         checked against the production shielded() for every feet position on each pulse.
Areas are clipped at the walkable floor. Projectile contact is suppressed so a
projectile keeps flying through the stationary hero (as in audit_boss_geometry).
The attack colour is the drawing in STRIKE; --legacy instead classifies the
colours used before this audit (mint/column, shots, lock bar, spores).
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
MINT, GOLD = '#c2ecc2', '#f4dd98'
FLOOR = 480
OUT = ROOT / 'evidence/boss-geometry/apep-moves'

PATCHES = {
    'weekly-apep.lua': [
        ('    local b=shape(spec,c,i)\n',
         "    local b=shape(spec,c,i)\n    if MAPLE_AUDIT then MAPLE_AUDIT(c.key,'band',b.lo,b.y-b.h,b.hi-b.lo,b.h+5) end\n"),
        ('   else\n    for _,a in ipairs(s.actors) do\n     if a.hp>0 and math.abs(a.x-p.x)<21',
         "   else\n    if MAPLE_AUDIT then MAPLE_AUDIT(c.key,'shot',p.x-13,p.y-14,26,28) end\n"
         '    for _,a in ipairs(s.actors) do\n     if a.hp>0 and math.abs(a.x-p.x)<21'),
        ("    if t==window[1] then\n     local final",
         "    if t==window[1] then\n     if MAPLE_AUDIT then MAPLE_AUDIT('WP17','field',0,0,0,0,function(x,y) return shielded({x=x,y=y,hp=1},w,spec) end) end\n     local final"),
    ],
    'weekly-apep-defense.lua': [
        (' local function strike(s,w,spec,e,a,n)\n',
         ' local function strike(s,w,spec,e,a,n)\n'
         "  if MAPLE_AUDIT and present(s,a) then MAPLE_AUDIT(e.cast and e.cast.key or e.role,'strike',e.x-76,spec.floorY-76,152,76) end\n"),
        ('   local done=d.t>=p.expires\n   local a=not done and sporeTarget(s,p)\n',
         '   local done=d.t>=p.expires\n'
         "   if MAPLE_AUDIT and not done and p.actor then MAPLE_AUDIT('WP07_RANGED','spore',p.x-7,p.y-14,14,28) end\n"
         '   local a=not done and not MAPLE_AUDIT_NOHIT and sporeTarget(s,p)\n'),
    ],
}


def field_rects(spec):
    """WP17: the reachable body area x12-948 (hero x20-940, +-8) minus the three dome boxes."""
    dome = spec.dome
    top = FLOOR - dome.safeHeight
    xs = sorted(dome.x.values())
    rects = [(12, 0, 936, top)]
    left = 12
    for x in xs:
        rects.append((left, top, x - dome.safeHalf - left, FLOOR - top))
        left = x + dome.safeHalf
    rects.append((left, top, 948 - left, FLOOR - top))
    return rects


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
        # Colours that meant "active" before this audit.
        if d.color == MINT and d.opacity in (None, .70) and not (d.w == 8 and d.h == 7):
            out.append((x, d.y, d.w, d.h))
        elif d.color == '#b7a786' and d.opacity == .70:
            out.append((x, d.y, d.w, d.h))
        elif d.color == GOLD and d.opacity is None and d.w == 8 and d.h == 16:
            out.append((x, d.y, d.w, d.h))
        elif d.color in ('#f0c879', '#dded8d'):
            out.append((x, d.y, d.w, d.h))
    return out


class Lab:
    def __init__(self, legacy_source):
        from runtime import runtime
        with patched_files(PATCHES):
            self.lua, self.core = runtime()
        self.lua.execute('MAPLE_AUDIT_NOHIT=true')
        self.same = self.lua.eval('function(a,b) return rawequal(a,b) end')
        self.recorded = []

        # Feet positions where the production shielded() disagrees with "body inside a dome box".
        mismatch = self.lua.eval('''function(f,xs,half,top,floor)
          local n=0
          for x=20,940 do for y=72,floor do
            local model=false
            for _,c in ipairs(xs) do if x-8>=c-half and x+8<=c+half and y-72>=top then model=true end end
            if (f(x,y) and true or false)~=model then n=n+1 end
          end end
          return n
        end''')
        self.field_mismatch = 0
        self.field_checks = 0

        def record(key, kind, x, y, w, h, probe=None):
            if probe is not None:
                dome = self.spec.dome
                self.field_mismatch += mismatch(probe, dome.x, dome.safeHalf, FLOOR - dome.safeHeight, FLOOR)
                self.field_checks += 1
            self.recorded.append((key, kind, x, y, w, h))
        self.lua.globals().MAPLE_AUDIT = record

    def arena(self, hero_x):
        from experience import LEVELS
        C = self.core
        s = C.new(12)
        C.action(s, 'story_start')
        C.grantExp(s, LEVELS[67]['maple_reference_total_exp_to_reach'], 'quest')
        C.enterStoryNode(s, 'sumeru-hub')
        C.enterStoryNode(s, 'apep-oasis-heart-arena')
        w, spec = C.currentWeeklyBoss(s)
        s.actors[2].hp = 0
        self.spec = spec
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
        a.x, a.y = self.hero
        f = self.core.captureWeeklyScenery(s, 'sprite', 'h48c32')
        return list(self.recorded), list(f.draws.values()), s.camera

    def expose(self, s, w, spec):
        a = s.actors[1]
        x0 = self.hero
        a.x, a.dir, a.atk, a.lock = w.primary.x - 34, 1, 10000, 0
        a.cd.normal = 0
        assert self.core.attack(s, a, 'normal')
        a.x = x0[0]
        assert w.stage == 'expose'

    def to_defense(self, s, w, spec, rows=None):
        self.expose(s, w, spec)
        while w.stage == 'expose':
            out = self.tick(s)
            if rows is not None:
                rows.append((w.stageTick if w.stage == 'expose' else spec.moves.WP05.total,) + out)
        assert w.stage == 'defense'
        d = w.defense
        d.queue = self.lua.table()
        d.waves = self.lua.table_from([True, True, True])
        d.lastWave = 10 ** 6

    def to_prime(self, s, w, spec, rows=None):
        self.to_defense(s, w, spec)
        w.defense.delta = 75
        self.tick(s)
        assert w.stage == 'rebirth'
        n = 0
        while w.stage == 'rebirth':
            out = self.tick(s)
            n += 1
            if rows is not None:
                rows.append((n,) + out)
        assert w.stage == 'prime'


def measure(lab, spec, ticks, legacy, image=None, crop=None):
    rows = []
    worst = None
    for t, recorded, draws, camera in ticks:
        hits = []
        for key, kind, x, y, w, h in recorded:
            hits.extend(field_rects(spec) if kind == 'field' else [(x, y, w, h)])
        drawn_rects = ink(draws, camera, legacy)
        hit, drawn = masks(hits, drawn_rects, FLOOR)
        if not hit.any() and not drawn.any():
            continue
        row = {'tick': t, 'hit': bool(hit.any()), 'drawn': bool(drawn.any()),
               'kinds': sorted({r[1] for r in recorded}), **compare(hit, drawn)}
        rows.append(row)
        score = (row['hit'] != row['drawn'], row['under_px'] + row['over_px'])
        if worst is None or score > worst[0]:
            worst = (score, t, hit, drawn, draws, camera)
    if image and worst:
        overlay(image.with_name(image.stem + f'-f{worst[1]}-mask.png'), worst[2], worst[3], crop)
        render(image.with_name(image.stem + f'-f{worst[1]}-screen.png'), worst[4], worst[5], worst[2], crop)
    return rows


def run_cast(lab, s, w, spec, key, stage):
    order = spec.order[1 if stage == 'dark' else 2]
    w.index = list(order.values()).index(key) + 1
    w.rest = 0
    ticks = []
    out = lab.tick(s)
    c = w.cast
    assert c and c.key == key, key
    ticks.append((c.t,) + out)
    while lab.same(w.cast, c):
        out = lab.tick(s)
        ticks.append((c.t,) + out)
    assert c.t == spec.moves[key].total
    return ticks, c


def unit_cast(lab, s, w, spec, role, side, key, limit=900):
    d = w.defense
    d.serial = 0 if side < 0 else 1
    d.queue = lab.lua.table_from([{'roles': [role], 'due': d.t + 1, 'index': 1}], recursive=True)
    ticks = []
    unit = None
    started = None
    for _ in range(limit):
        out = lab.tick(s)
        if unit is None:
            for e in d.units.values():
                if e.role == role:
                    unit = e
        if unit is not None and unit.cast and started is None:
            started = unit.cast
        if started is not None:
            t = started.t
            ticks.append((t,) + out)
            if not lab.same(unit.cast, started) or unit.hp <= 0:
                # Spores outlive the cast. Keep sampling until they are gone.
                while list(d.spores.values()) and _ < limit:
                    out = lab.tick(s)
                    t += 1
                    ticks.append((t,) + out)
                break
    assert started is not None and started.key == key, (role, key)
    return ticks


def cases(lab, legacy, outdir):
    results = {}
    frames = {}
    totals = {'totalFrames': 0, 'activeFrames': 0}

    def record(name, ticks, spec, presentation=False):
        rows = measure(lab, spec, ticks, legacy, None if legacy or presentation or not name.endswith('-L') else outdir / f'{name}.png')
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
        print(name, 'failed' if summary['failedTicks'] else 'ok', summary.get('hitPeriods'), summary.get('maxUnderPx'), summary.get('maxOverPx'), flush=True)

    for side, x in (('L', 300), ('R', 660)):
        for key in ('WP01', 'WP02', 'WP03', 'WP04', 'WP02_SHORT'):
            s, w, spec = lab.arena(x)
            ticks, _ = run_cast(lab, s, w, spec, key, 'dark')
            record(f'{key}-dark-{side}', ticks, spec)
        s, w, spec = lab.arena(x)
        rows = []
        lab.to_defense(s, w, spec, rows)
        record(f'WP05-{side}', rows, spec, True)
        s, w, spec = lab.arena(x)
        rows = []
        lab.to_prime(s, w, spec, rows)
        record(f'WP13-{side}', rows, spec, True)
        for key in ('WP14', 'WP15', 'WP01_PRIME', 'WP02_SHORT', 'WP03', 'WP04'):
            s, w, spec = lab.arena(x)
            lab.to_prime(s, w, spec)
            ticks, _ = run_cast(lab, s, w, spec, key, 'prime')
            record(f'{key}-prime-{side}', ticks, spec)
        # WP15 aimed at a hero standing on the side platform (cast y 355).
        s, w, spec = lab.arena(x)
        lab.to_prime(s, w, spec)
        lab.park(s, 185 if side == 'L' else 775, 355)
        ticks, c = run_cast(lab, s, w, spec, 'WP15', 'prime')
        assert c.y == 355
        record(f'WP15-upper-{side}', ticks, spec)
        # Shelter: WP16 protection, WP17 aftershocks, WP18 exhaustion.
        s, w, spec = lab.arena(x)
        lab.to_prime(s, w, spec)
        w.normal, w.rest = spec.dome.normalBetween, 0
        lab.tick(s)
        assert w.stage == 'shelter'
        pre, waves, weak = [], [], []
        total16 = spec.moves.WP16.total
        while w.stage == 'shelter':
            out = lab.tick(s)
            if w.stage != 'shelter':
                weak.append((0,) + out)
                break
            t = w.wave.t
            (pre if t < total16 else waves).append(((t if t < total16 else t - total16),) + out)
        while w.stage == 'weak':
            weak.append((w.stageTick,) + lab.tick(s))
        record(f'WP16-{side}', pre, spec, True)
        record(f'WP17-{side}', waves, spec)
        record(f'WP18-{side}', weak, spec, True)
        # Seedlings in the defense phase. The hero stands where the unit stops (or away for the heart branch).
        near = {'melee': 470 if side == 'L' else 490, 'ranged': 360 if side == 'L' else 600}
        far = 900 if side == 'L' else 60
        for role, key, name, hero in (
                ('melee', 'WP07', 'WP07', near['melee']), ('melee', 'WP07', 'WP07-heart', far),
                ('ranged', 'WP07_RANGED', 'WP07_RANGED', near['ranged']),
                ('ranged', 'WP07_RANGED', 'WP07_RANGED-heart', far),
                ('eater', 'WP09', 'WP09', 420 if side == 'L' else 540),
                ('barrier', 'WP11', 'WP11', 480), ('burst', 'WP12', 'WP12', 480)):
            s, w, spec = lab.arena(hero)
            lab.to_defense(s, w, spec)
            ticks = unit_cast(lab, s, w, spec, role, -1 if side == 'L' else 1, key)
            heart = name.endswith('heart') or key == 'WP11'
            record(f'{name}-{side}', ticks, spec, presentation=heart)
    return results, frames, totals


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--legacy', action='store_true', help='classify the colours used before this audit')
    p.add_argument('--out', type=Path, default=OUT)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    lab = Lab(a.legacy)
    results, frames, totals = cases(lab, a.legacy, a.out)
    name = 'legacy' if a.legacy else 'results'
    failed = sorted(k for k, v in results.items() if v['failedTicks'])
    write_json(a.out / f'{name}.json', {'fps': 60, 'floorY': FLOOR, 'attackColour': None if a.legacy else STRIKE,
                                        'failed': failed, 'cases': results})
    (a.out / f'{name}-frames.json.gz').write_bytes(
        gzip.compress(json.dumps(frames, separators=(',', ':')).encode(), mtime=0))
    failed_frames = sum(v['failedTicks'] for v in results.values())
    if not a.legacy:
        commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        write_json(a.out / 'stage.json', {
            'stage': {'kind': 'source-lua', 'sourceCommit': commit},
            'geometry': {'cases': len(results), 'failedFrames': failed_frames, **totals,
                         'fieldModelChecks': lab.field_checks, 'fieldModelMismatches': lab.field_mismatch}})
    print(f'{len(results) - len(failed)}/{len(results)} cases passed, {totals["totalFrames"]} frames, '
          f'{totals["activeFrames"]} with a hit area, {failed_frames} failed, '
          f'field model mismatches {lab.field_mismatch}/{lab.field_checks} pulses')
    return 1 if failed or lab.field_mismatch else 0


if __name__ == '__main__':
    sys.exit(main())
