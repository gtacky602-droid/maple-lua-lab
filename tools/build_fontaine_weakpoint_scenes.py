"""Capture the Emperor and Seahorse from earned Fontaine progression."""

import json
from argparse import ArgumentParser
from pathlib import Path

from field_battle_scenes import ROOT, FieldBattleScenes, verify_packed_draws
from test_earned_fontaine_emperor import ARENA as EMPEROR, FIELD, HUB, SOURCE, run as run_emperor
from test_earned_fontaine_seahorse import ARENA as SEAHORSE, BOSS as SEAHORSE_ID, run as run_seahorse


WORK = ROOT / 'work/fontaine-weakpoint-scenes'
EMPEROR_CUES = {
    ('FEC01', 64): ('claw-warning', '白鋏の挟み込み・床の予告'),
    ('FEC01', 108): ('claw-strike', '白鋏の挟み込み・挟む範囲'),
    ('FEC02', 66): ('fire-order', '熔弾の二落ち・着弾順の①と②'),
    ('FEC02', 96): ('first-arc', '熔弾の二落ち・①へ向かう熔弾'),
    ('FEC02', 112): ('first-impact', '熔弾の二落ち・①が着弾、②の予告'),
    ('FEC02', 148): ('second-arc', '熔弾の二落ち・②へ向かう熔弾'),
    ('FEC02', 160): ('second-impact', '熔弾の二落ち・②が着弾'),
    ('FEC03', 65): ('eruption-warning', '双角の噴火・床の予告'),
    ('FEC03', 124): ('eruption', '双角の噴火・噴火の範囲'),
    ('FEC03', 168): ('front-exposed', '双角が冷える・正面から反撃'),
}
SEAHORSE_CUES = {
    ('FSH01', 64): ('tail-warning', '尾ひれの横払い・床の予告'),
    ('FSH01', 102): ('tail-sweep', '尾ひれの横払い・掃く範囲'),
    ('FSH02', 58): ('bolt-warning', '真珠の双雷弾・射線の予告'),
    ('FSH02', 98): ('first-bolt', '真珠の双雷弾・1発目'),
    ('FSH02', 146): ('second-bolt', '真珠の双雷弾・2発目'),
    ('FSH03', 54): ('pearl-window', '真珠の雷落とし・真珠を狙える時間と着地点'),
    ('FSH03', 114): ('dive-airborne', '真珠の雷落とし・滞空中'),
    ('FSH03', 134): ('dive-impact', '真珠の雷落とし・着地の範囲'),
    ('FSH03', 168): ('landed-recovery', '着地して真珠が消灯・反撃'),
}


def build(source):
    scenes = FieldBattleScenes(WORK)
    packed_geometry = {EMPEROR: {}, SEAHORSE: {}}

    def capture(trip, cast, cue):
        name, label = cue
        arena = trip.state.story.node
        if name not in scenes.views[arena]:
            scenes.capture(trip, name, label, cast.move.id, cast.tick)
            packed_geometry[arena][name] = verify_packed_draws(trip)

    def observe_emperor(trip, cast):
        cue = EMPEROR_CUES.get((cast.move.id, cast.tick))
        if cue:
            if cue[0] == 'front-exposed':
                assert trip.frame().fieldBoss.exposureTicks == 144
            capture(trip, cast, cue)

    def observe_seahorse(trip, cast, interrupt):
        boss = trip.state.fieldSlots[SEAHORSE_ID].enemy
        if interrupt:
            if boss.weakpoint and boss.weakpoint.hits == 1:
                capture(trip, cast, ('pearl-one-hit', '真珠に1回命中・残り1回で中断'))
            if cast.interrupted:
                assert boss.x == cast.origin and boss.form == 'dim'
                capture(trip, cast, ('interrupted-recovery', '跳躍を中断・真珠が消灯'))
            return
        cue = SEAHORSE_CUES.get((cast.move.id, cast.tick))
        if cue:
            if cue[0] == 'dive-airborne':
                assert boss.flying and boss.y < 480
            if cue[0] == 'dive-impact':
                assert not boss.flying and boss.x == cast.dest
            capture(trip, cast, cue)

    emperor = run_emperor(source, observe_emperor, work=WORK)
    seahorse = run_seahorse(WORK / 'emperor-complete.json', observe_seahorse, work=WORK)
    assert emperor['returns'] == seahorse['interrupted']['returns'] == seahorse['landed']['returns'] == 0
    assert {node: len(views) for node, views in scenes.views.items()} == {EMPEROR: 10, SEAHORSE: 11}
    # Put the interruption path after the shared charge, before the completed dive.
    seahorse_order = [key for key, _ in SEAHORSE_CUES.values()]
    seahorse_order[6:6] = ['pearl-one-hit', 'interrupted-recovery']
    for order, key in enumerate(seahorse_order):
        scenes.views[SEAHORSE][key]['order'] = order
    scenes.write()
    routes = {arena: dict(entryLevel=result['entryLevel'], route=[HUB, FIELD, arena], saveKey=key)
              for arena, result, key in ((EMPEROR, emperor, 'emperor'), (SEAHORSE, seahorse, 'seahorse'))}
    proof = dict(emperor=emperor, seahorse=seahorse, packedGeometry=packed_geometry)
    for filename, data in [('route.json', routes), ('proof.json', proof)]:
        (WORK / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print(routes, flush=True)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save', type=Path, default=SOURCE)
    build(parser.parse_args().from_save.resolve())
