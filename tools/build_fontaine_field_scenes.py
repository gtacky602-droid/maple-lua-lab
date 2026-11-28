"""Record field boss scenes while replaying the earned Fontaine commissions."""

import json
import subprocess
import sys
from argparse import ArgumentParser

from field_battle_scenes import ROOT, FieldBattleScenes
import test_earned_fontaine_generator as generator
import test_earned_fontaine_icewind as icewind
import test_earned_fontaine_legatus as legatus
import test_earned_fontaine_tulpa as tulpa

WORK = ROOT / 'work/fontaine-field-scenes'

def build(source):
    scenes = FieldBattleScenes(WORK)

    def record(trip, cast, key, label):
        summon = cast.summon if key == 'half' else None
        scenes.capture(trip, key, label, cast.move.id, cast.tick, summon=summon)

    def generator_scene(trip, cast):
        if cast.move.kind != 'quake':
            return
        if cast.tick == 72:
            record(trip, cast, 'gravity-field', '低重力場・三連震の予告')
        if cast.tick == 146:
            record(trip, cast, 'second-pulse', '三連震・2発目')
        if cast.tick == cast.move.recover:
            record(trip, cast, 'recovery', '重力場が消えた後の反撃')

    def tulpa_scene(trip, cast, stop):
        summon = cast.move.summon
        if not summon:
            return
        if stop and cast.tick == summon.spawn:
            record(trip, cast, 'half', '半人前が出現・合流までの残り時間')
        if cast.tick == summon.merge:
            key, label = ('blocked', '合流を阻止した後の水波') if stop else ('merged', '合流成功で広がった水波')
            record(trip, cast, key, label)

    def icewind_scene(trip, cast):
        move = cast.move
        if not move.id.endswith('03'):
            return
        if cast.tick == move.lock:
            record(trip, cast, 'finale', '終幕の予告・回避する順番')
        if cast.tick == move.recover:
            record(trip, cast, 'recovery', '二人の動きが止まる反撃時間')

    def legatus_scene(trip, cast, stop):
        rules = cast.move.resonator
        if not rules:
            return
        if stop and cast.tick == rules.spawn:
            record(trip, cast, 'resonator', '共鳴器が出現・破壊までの残り時間')
        if not stop and cast.tick == rules.release:
            record(trip, cast, 'release', '共鳴器を残したときの音波')
        if stop and cast.interrupted and cast.tick == cast.ends - rules.stagger:
            record(trip, cast, 'interrupted', '共鳴器を破壊・反撃時間')

    route = dict(generator=generator.run(source, generator_scene),
                 tulpa=tulpa.run(tulpa.SOURCE, tulpa_scene),
                 icewind=icewind.run(icewind_scene))
    subprocess.run([sys.executable, '-X', 'utf8', str(ROOT / 'test_fontaine_navia_photo.py'),
                    '--earned', '--work-only'], cwd=ROOT, check=True)
    route['legatus'] = legatus.run(legatus_scene)
    assert sorted(len(views) for views in scenes.views.values()) == [2, 2, 3, 3, 3]
    scenes.write()
    (WORK / 'route.json').write_text(json.dumps(route, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print({node: list(views) for node, views in scenes.views.items()})


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save', default=generator.SOURCE)
    build(parser.parse_args().from_save)
