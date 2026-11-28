"""Capture the late Sumeru field bosses from the earned Drake checkpoint."""

import json
from argparse import ArgumentParser
from pathlib import Path

from field_battle_scenes import ROOT, FieldBattleScenes
from test_earned_sumeru_baptist import ARENA as BAPTIST, run as run_baptist
from test_earned_sumeru_dendro_matrix import BOSSES, ENTRY, FOREST, HUB, run as run_dendro
from test_earned_sumeru_wenut import ARENA as WENUT, run as run_wenut


WORK = ROOT / 'work/sumeru-desert-scenes'
SOURCE = ROOT / 'work/sumeru-cavern-scenes/aeonblight-complete.json'
DENDRO = BOSSES[0][2]
SCENES = {
    DENDRO: {
        ('FHD01', 48): ('vine-warning', '蔓鞭の二振り・床の予告'),
        ('FHD01', 152): ('vine-second', '蔓鞭の二振り・2撃目'),
        ('FHD02', 96): ('plunge-airborne', '蔓球の一落ち・滞空中'),
        ('FHD02', 116): ('plunge-impact', '蔓球が着地・床の衝撃'),
        ('FHD02', 144): ('exposed-core', '核が地表に降りる・反撃2.4秒'),
        ('FHD03', 58): ('seeds-charge', '三粒の草弾・射線の予告'),
        ('FHD03', 172): ('seed-third', '三粒の草弾・3発目'),
    },
    WENUT: {
        ('FWN01', 48): ('sweep-warning', '砂を払う横薙ぎ・床の予告'),
        ('FWN01', 111): ('sweep-active', '砂を払う横薙ぎ・攻撃範囲'),
        ('FWN02', 116): ('low-wind', '低い風線・風の帯'),
        ('FWN03', 62): ('dive', '砂へ潜る・出現印が残る'),
        ('FWN03', 98): ('underground', '砂の下・出現までのゲージ'),
        ('FWN03', 116): ('emerge', '印の位置から頭が出る'),
        ('FWN03', 152): ('first-orb', '双風弾・1発目'),
        ('FWN03', 200): ('second-orb', '双風弾・2発目'),
        ('FWN03', 240): ('head-down', '頭を下げる・反撃時間'),
    },
    BAPTIST: {
        ('FIB01', 42): ('bolt-warning', '二つの詠弾・射線と番号'),
        ('FIB01', 136): ('bolt-second', '二つの詠弾・2発目'),
        ('FIB02', 48): ('crystal-warning', '斜列の落晶・番号順の予告'),
        ('FIB02', 152): ('crystal-second', '斜列の落晶・2番への着弾'),
        ('FIB03', 60): ('rings-warning', '三環の順爆・三つの元素と番号'),
        ('FIB03', 122): ('ring-first', '三環の順爆・1番が発動'),
        ('FIB03', 158): ('ring-second', '三環の順爆・2番が発動'),
        ('FIB03', 210): ('chant-ended', '詠唱終了・反撃時間'),
    },
}


def build(source):
    scenes = FieldBattleScenes(WORK)

    def observe(trip, move, tick):
        arena = trip.state.story.node
        cue = SCENES[arena].get((move, tick))
        if not cue or cue[0] in scenes.views[arena]:
            return
        frame = trip.frame().fieldBoss
        if cue[0] == 'exposed-core':
            assert frame.coreWindowTicks == 144 and not frame.flying
        elif cue[0] == 'underground':
            assert frame.underground and frame.emergeTicks == 16
        elif cue[0] == 'emerge':
            assert not frame.underground and not frame.emergeTicks
        elif cue[0] == 'rings-warning':
            assert [mark.order for mark in frame.warnings.values()] == [1, 2, 3]
            assert len({mark.element for mark in frame.warnings.values()}) == 3
        scenes.capture(trip, *cue, move, tick)

    dendro = run_dendro(source, observe=observe, work=WORK)
    wenut = run_wenut(WORK / 'asimon-complete.json', observe=observe, work=WORK)
    baptist = run_baptist(WORK / 'wenut-complete.json', observe=observe, work=WORK)
    assert dendro['returns'] == wenut['returns'] == baptist['returns'] == 0
    assert {node: set(views) for node, views in scenes.views.items()} == {
        node: {key for key, _ in markers.values()} for node, markers in SCENES.items()
    }
    scenes.write()
    routes = {
        DENDRO: dict(entryLevel=dendro['trials']['dendro-hypostasis']['levelAtEntry'],
                     route=[HUB, FOREST, DENDRO], saveKey='dendro-hypostasis'),
        WENUT: dict(entryLevel=wenut['combat']['levelAtEntry'], route=[HUB, ENTRY, WENUT], saveKey='wenut'),
        BAPTIST: dict(entryLevel=74, route=[HUB, ENTRY, BAPTIST], saveKey='baptist'),
    }
    for filename, data in [('proof.json', dict(dendro=dendro, wenut=wenut, baptist=baptist)),
                           ('route.json', routes)]:
        (WORK / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print(routes, flush=True)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save', type=Path, default=SOURCE)
    build(parser.parse_args().from_save.resolve())
