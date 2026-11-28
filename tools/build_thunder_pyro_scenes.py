"""Capture the first Thunder Manifestation and Pyro Hypostasis battles in Inazuma."""

import json
from argparse import ArgumentParser
from pathlib import Path

from field_battle_scenes import ROOT, FieldBattleScenes
from test_earned_inazuma_thunder_pyro import ENCOUNTERS, quests, run

WORK = ROOT / 'work/thunder-pyro-scenes'
SOURCE = ROOT / 'work/earned-inazuma-bosses/array-complete.json'
SCENES = {
    ('FTM01', 48): ('wing-warning', '翼の一旋・床の予告'),
    ('FTM01', 101): ('wing-strike', '翼の一旋・羽を広げる'),
    ('FTM02', 138): ('third-feather', '三枚の雷羽・3発目'),
    ('FTM03', 90): ('dash-airborne', '低空の雷走・行き先が固定'),
    ('FTM03', 118): ('dash-travel', '低空の雷走・突進中'),
    ('FTM03', 156): ('wing-down', '翼を下ろす・反撃時間'),
    ('FHP01', 54): ('boar-warning', '炎猪の駆け抜け・走路の予告'),
    ('FHP01', 116): ('boar-charge', '炎猪の駆け抜け・突進中'),
    ('FHP02', 174): ('snake-third-shot', '炎蛇の三射・3発目'),
    ('FHP03', 96): ('fist-airborne', '炎拳の滞空と着地点'),
    ('FHP03', 116): ('fist-landing', '炎拳が着地・飛沫の範囲'),
    ('FHP03', 144): ('core-recovery', '炎がほどける・反撃時間'),
}


def build(source):
    scenes = FieldBattleScenes(WORK)

    def observe(trip, boss, cast):
        move, tick = cast.move.id, cast.tick
        cue = SCENES.get((move, tick))
        if not cue:
            return
        if cue[0] in ('dash-airborne', 'fist-airborne'):
            field = trip.frame().fieldBoss
            assert field.flying and boss.y < 480 and field.destinationX == cast.dest
        scenes.capture(trip, *cue, move, tick)

    record = run(source, observe=observe, work=WORK)
    assert record['returns'] == 0
    assert {arena:len(views) for arena,views in scenes.views.items()} == {
        'thunder-field-crest': 6, 'pyro-hypostasis-field-terrace': 6,
    }
    scenes.write()
    routes = {}
    for name, _, _, arena, quest, level in ENCOUNTERS:
        battle = record['trials'][name]
        assert battle['entryLevel'] == level and battle['hpBefore'] == battle['hpAfter']
        routes[arena] = {**battle, 'route':[quests[quest]['hub'], *battle['route']], 'saveKey':name}
    for filename, data in [('proof.json', record), ('route.json', routes)]:
        (WORK / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', 'utf8')
    print({arena:list(views) for arena,views in scenes.views.items()})


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save', type=Path, default=SOURCE)
    build(parser.parse_args().from_save.resolve())
