"""Capture the Array and Enkanomiya pair from earned Inazuma progression."""

import json
from argparse import ArgumentParser
from pathlib import Path

from field_battle_scenes import ROOT, FieldBattleScenes
from runtime import native
from test_coop_local import expand_rectangles
from test_earned_enkanomiya_bathysmal import ARENA as PAIR, BOSS as PAIR_ID, CAMP, DEPTH, run as run_pair
from test_earned_inazuma_bosses import ENCOUNTERS, PORT, run as run_inazuma


WORK = ROOT / 'work/inazuma-array-pair-scenes'
INAZUMA_SAVE = ROOT / 'work/liyue-fresh-route/inazuma-save.json'
PAIR_SAVE = ROOT / 'work/island-serpent-scenes/wolflord-complete.json'
ARRAY = ENCOUNTERS[1][3]
SCENES = {
    ('FPA01', 48): ('blade-warning', '機刃の横断・床の予告'),
    ('FPA01', 98): ('blade-swipe', '機刃の横断・攻撃中'),
    ('FPA02', 45): ('wheel-warning', '回転刃の一走・走路の予告'),
    ('FPA02', 101): ('wheel-travel', '回転刃の一走・突進中'),
    ('FPA03', 54): ('rocket-warning', '機核の跳躍落下・着地点の予告'),
    ('FPA03', 96): ('rocket-airborne', '機核の跳躍落下・滞空中'),
    ('FPA03', 118): ('rocket-impact', '機核の跳躍落下・着地'),
    ('FPA03', 150): ('array-recovery', '機核が着地・反撃時間'),
    ('FBH01', 42): ('tail-warning', '交代する旋尾・振る個体の番号'),
    ('FBH01', 92): ('tail-sweep', '交代する旋尾・尾を振る範囲'),
    ('FBH02', 48): ('volley-warning', '氷雷の二吐息・二体の射線'),
    ('FBH02', 88): ('ice-bolt', '氷雷の二吐息・氷①の弾'),
    ('FBH02', 160): ('thunder-bolt', '氷雷の二吐息・雷②の弾'),
    ('FBH03', 54): ('relay-warning', '跳躍リレー・二つの着地点'),
    ('FBH03', 96): ('ice-airborne', '跳躍リレー・氷①が先に跳ぶ'),
    ('FBH03', 116): ('ice-landing', '跳躍リレー・氷①の着地'),
    ('FBH03', 216): ('thunder-airborne', '跳躍リレー・雷②が次に跳ぶ'),
    ('FBH03', 236): ('thunder-landing', '跳躍リレー・雷②の着地'),
    ('FBH03', 270): ('pair-recovery', '二体が伏せる・共通HPへの反撃'),
}


def verify_packed_draws(trip):
    """Check the full ordered rectangle stream at this captured combat state."""
    state = trip.state
    camera, packed = state.camera, state.packRectArt
    counts = {}
    try:
        state.camera = round(camera)
        for profile in ('h48c32', 'h32c16'):
            state.packRectArt = False
            plain = native(trip.core.frame(state, 'rect', profile))
            state.packRectArt = True
            packet = native(trip.core.frame(state, 'rect', profile))
            assert list(expand_rectangles(packet)) == plain['draws'], (state.story.node, profile)
            counts[profile] = len(plain['draws'])
    finally:
        state.camera, state.packRectArt = camera, packed
    return counts


def build(inazuma_save, pair_save):
    scenes = FieldBattleScenes(WORK)
    packed_geometry = {ARRAY: {}, PAIR: {}}

    def capture(trip, move, tick):
        cue = SCENES.get((move, tick))
        arena = trip.state.story.node
        if not cue or cue[0] in scenes.views[arena]:
            return
        frame = trip.frame().fieldBoss
        if cue[0] == 'rocket-airborne':
            assert frame.form == 'rocket' and frame.flying
        elif cue[0] == 'array-recovery':
            assert frame.form == 'core' and frame.recovering
        elif cue[0] in ('ice-airborne', 'thunder-airborne'):
            flying = 1 if cue[0] == 'ice-airborne' else 2
            assert frame.bodies[flying].y < 440 and frame.bodies[3-flying].y == 480
        elif cue[0] == 'pair-recovery':
            lead = trip.state.fieldSlots[PAIR_ID].enemy
            assert frame.recovering and frame.hp == lead.hp == lead.fieldPartner.hp
        scenes.capture(trip, *cue, move, tick)
        packed_geometry[arena][cue[0]] = verify_packed_draws(trip)
        if cue[0] == 'pair-recovery':
            parts = scenes.views[arena][cue[0]]['parts']
            assert len(parts) == 2 and all(part['h'] == 94 and 'w' in part for part in parts)

    def observe_array(trip, boss, cast):
        capture(trip, cast.move.id, cast.tick)

    inazuma = run_inazuma(inazuma_save, observe_array=observe_array, work=WORK)
    pair = run_pair(pair_save, observe=capture, work=WORK)
    assert inazuma['returns'] == pair['returns'] == 0
    assert {node: len(views) for node, views in scenes.views.items()} == {ARRAY: 8, PAIR: 11}
    scenes.write()
    array = inazuma['trials']['array']
    routes = {
        ARRAY: dict(entryLevel=array['level'], route=[PORT, *array['route']], saveKey='array'),
        PAIR: dict(entryLevel=54, route=[CAMP, DEPTH, PAIR], saveKey='bathysmal'),
    }
    proof = dict(inazuma=inazuma, bathysmal=pair, packedGeometry=packed_geometry)
    for filename, data in [('route.json', routes), ('proof.json', proof),
                           ('bathysmal-proof.json', pair)]:
        (WORK / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print(routes, flush=True)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--inazuma-save', type=Path, default=INAZUMA_SAVE)
    parser.add_argument('--pair-save', type=Path, default=PAIR_SAVE)
    options = parser.parse_args()
    build(options.inazuma_save.resolve(), options.pair_save.resolve())
