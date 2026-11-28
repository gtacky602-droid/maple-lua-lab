"""Capture the two cavern encounters as part of the earned Sumeru route."""

import json
from argparse import ArgumentParser
from pathlib import Path

from field_battle_scenes import ROOT, FieldBattleScenes
from test_earned_sumeru_canopy_drake import ARENA as DRAKE, run as run_canopy
from test_earned_sumeru_opening_bosses import BOSSES, FOREST, HUB, SOURCE, run as run_opening


WORK = ROOT / 'work/sumeru-cavern-scenes'
VINE = BOSSES[1][2]
VINE_SCENES = {
    ('FER01', 48): ('slam-warning', '首落とし・床の予告'),
    ('FER01', 98): ('slam-impact', '首落とし・花冠を地面へ'),
    ('FER01', 120): ('ground-spark', '首落としから走雷へ'),
    ('FER02', 136): ('second-bolt', '双枝の雷弾・2発目'),
    ('FER03', 48): ('rain-warning', '三点の落雷・番号順の予告'),
    ('FER03', 152): ('second-strike', '三点の落雷・2番への着弾'),
    (None, 0): ('root-core-down', '根元の核を破壊・4秒ダウン'),
}
DRAKE_SCENES = {
    ('FAD01', 48): ('wing-warning', '双翼刃の二連・床の予告'),
    ('FAD01', 158): ('wing-second', '双翼刃の二連・2撃目'),
    ('FAD02', 48): ('cannon-core', '胸砲の予告・胸部コア露出'),
    ('FAD02', 168): ('third-shot', '胸砲の3射目・コアが閉じた後'),
    ('FAD03', 102): ('charge-airborne', '低空突進・離陸と走路の予告'),
    ('FAD03', 130): ('charge-travel', '低空突進・走路を移動'),
    (None, 0): ('chest-core-down', '胸部コアで中断・2.5秒ダウン'),
}


def build(source):
    scenes = FieldBattleScenes(WORK)
    expected = {VINE: VINE_SCENES, DRAKE: DRAKE_SCENES}

    def observe(trip, move, tick):
        node = trip.state.story.node
        cue = expected[node].get((move, tick))
        if not cue or cue[0] in scenes.views[node]:
            return
        frame = trip.frame().fieldBoss
        if cue[0] == 'cannon-core':
            assert frame.weakpoint and frame.coreWindowTicks == 114
        elif cue[0] == 'third-shot':
            assert not frame.weakpoint
        elif cue[0] == 'charge-airborne':
            assert frame.flying and frame.y == 408
        elif not move:
            down = 240 if node == VINE else 150
            assert frame.downTicks in (down - 1, down)
        scenes.capture(trip, *cue, move, tick)

    opening = run_opening(source, observe=observe, work=WORK)
    canopy = run_canopy(WORK / 'electro-regisvine-complete.json', observe=observe, work=WORK)
    assert opening['partyWipes'] == canopy['returns'] == 0
    assert {node: set(views) for node, views in scenes.views.items()} == {
        node: {key for key, _ in markers.values()} for node, markers in expected.items()
    }
    scenes.write()
    vine = opening['trials']['electro-regisvine']
    drake = canopy['combat']
    routes = {
        VINE: dict(entryLevel=vine['level'], route=[HUB, FOREST, VINE], saveKey='electro-regisvine'),
        DRAKE: dict(entryLevel=drake['levelAtEntry'], route=[HUB, FOREST, DRAKE], saveKey='aeonblight'),
    }
    for filename, data in [('proof.json', dict(opening=opening, canopy=canopy)), ('route.json', routes)]:
        (WORK / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print(routes, flush=True)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save', type=Path, default=SOURCE)
    build(parser.parse_args().from_save.resolve())
