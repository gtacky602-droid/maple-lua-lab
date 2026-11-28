"""Capture the wind and lightning field encounters from earned early saves."""

import json

from field_battle_scenes import ROOT, FieldBattleScenes
from runtime import runtime
from test_earned_starter_bosses import ENCOUNTERS, clear_encounter


WORK = ROOT / 'work/mondstadt-hypostasis-scenes'
SCENES = {
    ('FA01', 42): ('clap-warning', '挟み掌・地面の予告'),
    ('FA01', 85): ('clap-shut', '挟み掌・左右の外殻が閉じる'),
    ('FA02', 84): ('drop-descent', '落圧・外殻が降りる'),
    ('FA02', 98): ('drop-impact', '落圧・着地の衝撃'),
    ('FA03', 76): ('first-vortex', '二つの小旋風・1発目'),
    ('FA03', 104): ('both-vortices', '二つの小旋風・2本が通過'),
    ('FA03', 168): ('wind-core', '核が静止・足元から反撃'),
    ('FE01', 53): ('fist-warning', '三形の連撃・グーの予告'),
    ('FE01', 80): ('fist-impact', '三形の連撃・グー'),
    ('FE01', 140): ('shears-impact', '三形の連撃・チョキ'),
    ('FE01', 177): ('palm-warning', '三形の連撃・パーの予告'),
    ('FE01', 206): ('palm-impact', '三形の連撃・パー'),
    ('FE02', 42): ('drill-warning', '直進ドリル・走路の予告'),
    ('FE02', 98): ('drill-travel', '直進ドリル・突進の途中'),
    ('FE03', 90): ('first-wave', '二つの低い雷波・1発目'),
    ('FE03', 162): ('second-wave', '二つの低い雷波・2発目'),
    ('FE03', 210): ('lightning-core', '足元の核に反撃・1秒'),
}


def build():
    scenes = FieldBattleScenes(WORK)

    def observe(trip, move, tick):
        cue = SCENES.get((move, tick))
        arena = trip.state.story.node
        if not cue or cue[0] in scenes.views[arena]:
            return
        if cue[0].endswith('-core'):
            assert trip.frame().fieldBoss.recovering
        scenes.capture(trip, *cue, move, tick)
        parts = scenes.views[arena][cue[0]]['parts']
        assert parts[-1]['name'] == '元素の核'
        assert (len(parts) == 1) == cue[0].endswith('-core')

    engine = runtime()
    records, routes = {}, {}
    for row in ENCOUNTERS:
        name, _, arena, hub, _ = row
        if name not in ('anemo', 'electro'):
            continue
        result = clear_encounter(engine, row, observe=observe, work=WORK)
        records[name] = result
        routes[arena] = dict(entryLevel=result['level'], route=[hub, *result['route']], saveKey=name)
    assert {node: len(views) for node, views in scenes.views.items()} == {
        'anemo-field-basin': 7, 'electro-field-shelf': 10,
    }
    scenes.write()
    for filename, data in [('proof.json', records), ('route.json', routes)]:
        (WORK / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print(routes, flush=True)


if __name__ == '__main__':
    build()
