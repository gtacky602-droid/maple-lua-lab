"""Capture the Jadeplume and Matrix fights on earned Sumeru routes."""

import json

from field_battle_scenes import ROOT, FieldBattleScenes, verify_packed_draws
import test_earned_sumeru_dendro_matrix as matrix
import test_earned_sumeru_opening_bosses as opening


WORK = ROOT/'work/sumeru-opening-atlas-scenes'
JADE, MATRIX = 'sumeru-jadeplume-grove','asimon-field-ruins'
MATRIX_ID = 'boss-24050101'
JADE_CUES = {
    ('FJ01',44): ('peck-warning','二度ついばむ・一撃目の予告'),
    ('FJ01',69): ('peck-first','二度ついばむ・一撃目'),
    ('FJ01',94): ('peck-next','二度ついばむ・二撃目の予告'),
    ('FJ01',110): ('peck-second','二度ついばむ・二撃目'),
    ('FJ01',132): ('peck-recover','ついばみを終える・反撃'),
    ('FJ02',55): ('leap-crouch','跳びかかり・着地点を示してかがむ'),
    ('FJ02',81): ('leap-lift','跳びかかり・空中へ'),
    ('FJ02',91): ('leap-top','跳びかかり・最も高い位置'),
    ('FJ02',112): ('leap-land','跳びかかり・着地'),
    ('FJ02',138): ('leap-recover','着地から体勢を立て直す・反撃'),
    ('FJ03',55): ('spores-warning','三粒の胞子・①②③の予告'),
    ('FJ03',95): ('spores-fall','胞子①が降る'),
    ('FJ03',110): ('spores-first','胞子①が着弾'),
    ('FJ03',146): ('spores-second','胞子②が着弾'),
    ('FJ03',183): ('spores-third','胞子③が着弾'),
    ('FJ03',200): ('spores-recover','胞子の攻撃を終える・反撃'),
}
MATRIX_CUES = {
    ('FMT01',56): ('ray-warning','二機の直線照射・照射帯を示す'),
    ('FMT01',101): ('ray-first','一機目の直線照射'),
    ('FMT01',161): ('ray-second','二機目の直線照射'),
    ('FMT01',198): ('ray-recover','直線照射を終える・反撃'),
    ('FMT02',56): ('pillars-warning','三点の光柱・床に①②③'),
    ('FMT02',111): ('pillars-first','光柱①が発生'),
    ('FMT02',153): ('pillars-second','光柱②が発生'),
    ('FMT02',195): ('pillars-third','光柱③が発生'),
    ('FMT02',218): ('pillars-recover','光柱を終える・反撃'),
    ('FMT03',60): ('cloak-warning','透影移動・放電位置の予告'),
    ('FMT03',82): ('cloak-transit','半透明の外装と移動する核'),
    ('FMT03',98): ('cloak-late','放電位置に向かう核'),
    ('FMT03',114): ('cloak-reveal','移動先で外装が見える'),
    ('FMT03',149): ('cloak-discharge','一閃放電'),
    ('FMT03',186): ('cloak-recover','放電を終える・反撃'),
}


def write(name,data):
    (WORK/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def build():
    scenes = FieldBattleScenes(WORK)
    packed = {JADE:{},MATRIX:{}}

    def capture(trip, key, label, move, tick):
        arena = trip.state.story.node
        if key not in scenes.views[arena]:
            scenes.capture(trip,key,label,move,tick)
            packed[arena][key]=verify_packed_draws(trip)

    def observe_jade(trip,move,tick):
        cue=JADE_CUES.get((move,tick))
        if cue:
            capture(trip,*cue,move,tick)

    def observe_matrix(trip,move,tick):
        cue=MATRIX_CUES.get((move,tick))
        if cue:
            capture(trip,*cue,move,tick)
        boss=trip.state.fieldSlots[MATRIX_ID].enemy
        if move=='FMT03' and 72<=tick<108 and boss.hp<boss.maxhp:
            capture(trip,'cloak-hit','透影移動中に核へ通常攻撃が通る',move,tick)

    jade = opening.run(opening.SOURCE, observe_jadeplume=observe_jade, work=WORK)
    print('Jadeplume',jade['trials']['jadeplume']['report'],len(scenes.views[JADE]),flush=True)
    asimon = matrix.run(matrix.SOURCE, observe_matrix=observe_matrix, work=WORK)
    print('Matrix',asimon['trials']['asimon']['report'],len(scenes.views[MATRIX]),flush=True)
    assert asimon['trials']['asimon']['normalHitDuringCloak']
    assert len(scenes.views[JADE])==16 and len(scenes.views[MATRIX])==16,(
        list(scenes.views[JADE]),list(scenes.views[MATRIX]),
    )
    for key in ('cloak-transit','cloak-late','cloak-hit'):
        assert scenes.views[MATRIX][key]['parts'][0]['opacity']==.45
    assert scenes.views[JADE]['leap-top']['parts'][0]['hover']>70
    scenes.write()
    write('route.json',{JADE:dict(route=[opening.HUB,opening.FOREST,JADE],saveKey='jadeplume'),
                        MATRIX:dict(route=[matrix.HUB,matrix.ENTRY,MATRIX],saveKey='asimon')})
    write('proof.json',dict(opening=jade,matrix=asimon,packedGeometry=packed))


if __name__=='__main__':
    build()
