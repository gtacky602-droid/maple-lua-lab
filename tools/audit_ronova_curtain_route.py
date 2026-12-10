"""Exercise movement and log actual RN07 damage with unmodified elapsed-time physics."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experience import LEVELS
from runtime import runtime

from argparse import ArgumentParser
from unittest.mock import patch
import subprocess


def runtime_with_view(ref):
    if not ref:
        return runtime()
    # Replay the same controls with only the view restored to a named revision.
    source = subprocess.check_output(['git', 'show', f'{ref}:stygian-ronova-view.lua'],
                                     cwd=ROOT).decode('utf8')
    original = Path.read_text
    def read(path, *args, **kwargs):
        if path == ROOT / 'stygian-ronova-view.lua':
            return source
        return original(path, *args, **kwargs)
    with patch.object(Path, 'read_text', read):
        return runtime()


def setup(wanderer):
    s = core.new(12)
    core.action(s, 'story_start')
    core.grantExp(s, LEVELS[163]['maple_reference_total_exp_to_reach'], 'quest')
    core.enterStoryNode(s, 'snezhnaya-hub')
    if wanderer:
        core.action(s, 'companion:wanderer')
        assert s.companion == 'wanderer'
    slots = [['SK04']] + [[] for _ in range(7)]
    ok, reason = core.configure(s, lua.table_from(slots, recursive=True))
    assert ok, reason
    core.action(s, 'story_accept:stygian-ronova-commission')
    # Arena/card fixtures end at spawn. From this point provide inputs only.
    core.enterStoryNode(s, 'sne-stygian-last-gate')
    core.action(s, 'stygian_start:ronova:normal:troupe')
    run = s.endgameRun
    assert run and run.status == 'fighting'
    run.orders[1] = lua.table_from(['RN07'])
    return s, run


def route(name):
    wanderer = name == 'wanderer_hover'
    s, run = setup(wanderer)
    if wanderer:
        core.action(s, 'swap')
        assert s.active == 2
    a = s.actors[s.active]
    rows, losses, actions = [], [], []
    platforms = [{k: p[k] for k in ('x', 'y', 'w')} for _, p in s.platforms.items()]
    def action(key):
        actions.append([i, key])
        core.action(s, key)
    lifted = hovered = False
    for i in range(750):
        before = a.hp
        c = run.cast
        t = c.t if c else None
        if c and c.serial > 1:
            break
        # Walk from the left spawn to the middle platform and jump up to it.
        right = a.x < 480 and t is None
        if name != 'floor' and t is None and a.ground and a.y >= 470 and a.x >= 353:
            action('jump')
        if c and name != 'floor' and t == 18:
            action('jump')
        if c and wanderer and t == 38:
            action('skill1')
        if c and name == 'jump_and_updraft' and t == 38:
            action('slot1')
        # Leave the safe lane after lock. The stream starts on the upper platform.
        left = bool(c and t >= 51 and a.x > 155)
        core.step(s, 1/60, lua.table_from({'right': right, 'left': left, 'jump': True}))
        if s.updraft:
            lifted = True
        if wanderer and (a.floatUntil or 0) > s.t:
            hovered = True
        c = run.cast
        if not c:
            continue
        row = {'frame': i, 'tick': c.t, 'x': round(a.x, 2), 'feet': round(a.y, 2),
               'torso': round(a.y - 32, 2), 'head': round(a.y - 58, 2), 'hp': a.hp}
        rows.append(row)
        if a.hp < before:
            f = core.frame(s, 'rect', 'standard')
            fills = [d for _, d in f.draws.items() if d.kind == 'rect' and d.color == '#ff91a8'
                     and d.translucentFill and (d.opacity or 1) > 0]
            visible = {}
            for point in ('feet', 'torso', 'head'):
                height = row[point]
                if not 0 <= height < 540:
                    visible[point] = None
                else:
                    # At floor level sample the last pixel of the standing body.
                    y = min(479.5, height)
                    visible[point] = any(d.x <= a.x - s.camera < d.x + d.w and d.y <= y < d.y + d.h
                                         for d in fills)
            losses.append(dict(row, hp_before=before, damage=before-a.hp, danger_visible=visible))
    if wanderer:
        assert hovered, 'Wanderer did not enter his float state'
    return {'name': name, 'platforms': platforms, 'actions': actions, 'updraft_observed': lifted,
            'hover_observed': hovered,
            'minimum_feet': min(r['feet'] for r in rows), 'damage': losses, 'frames': rows}


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('--view-ref')
    p.add_argument('--out', type=Path, default=ROOT / 'evidence/boss-geometry/RN07-reachability.json')
    args = p.parse_args()
    lua, core = runtime_with_view(args.view_ref)
    cases = [route(n) for n in ['floor', 'jump', 'jump_and_updraft', 'wanderer_hover']]
    dst = args.out
    assert all(c['damage'] for c in cases)
    if not args.view_ref:
        for case in cases:
            for loss in case['damage']:
                assert all(v is not False for v in loss['danger_visible'].values()), loss
        before_file = ROOT / 'evidence/boss-geometry/RN07-before-route.json'
        before = json.loads(before_file.read_text(encoding='utf8'))
        for old, new in zip(before, cases, strict=True):
            assert old['name'] == new['name'] and old['frames'] == new['frames'], new['name']
            assert old['actions'] == new['actions'], new['name']
    dst.write_text(json.dumps(cases, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf8')
    for case in cases:
        print(case['name'], case['updraft_observed'], case['minimum_feet'], case['damage'], case['platforms'])

