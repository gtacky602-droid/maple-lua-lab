"""Capture all twelve earned Night's Trial routes and their combat telegraphs."""
import json

from field_battle_scenes import ROOT, FieldBattleScenes, read
from runtime import runtime
from test_earned_night_trial_combat import HUB, replay
from test_earned_survey_itineraries import nodes

WORK = ROOT/'work/natlan-night-trial-scenes'
STRIKE_KEYS = ('first-strike', 'second-strike', 'third-strike')


def replay_with_scenes(engine, spec, scenes):
    arena = spec['node']
    sustained = max(spec['moves'], key=lambda move: len(move['steps']))
    short, = [move for move in spec['moves'] if move is not sustained]
    launch, = short['steps']
    steps = sustained['steps']
    headings = {}
    expected = ['signature', 'warning', *STRIKE_KEYS[:len(steps)], 'recovery']

    def before_entry(trip, entrance):
        path = [HUB, entrance, arena]
        if nodes[arena].get('travelerTrial'):
            # Reuse the high ledge approach tested for the solo entry.
            path = [HUB, 'nat-wp-72414', 'tepeacac-waterfall-wall', entrance, arena]
            headings.update(entryWarp=path[1], soloEntry=True)
        else:
            headings['atlasSearch'] = spec['name']
        (WORK/f'{arena}-ready.json').write_text(json.dumps(trip.snapshot(), ensure_ascii=False)+'\n', 'utf8')
        headings.update(route=path, saveKey=arena)

    def capture(trip, cast):
        key = label = None
        move, tick = cast.move.id, cast.tick
        if move == short['id'] and tick == launch['first']:
            key, label = 'signature', short['title']+'・発動'
        elif move == sustained['id']:
            label = sustained['title']
            if tick < steps[0]['first']:
                key, label = 'warning', label+'・'+str(len(steps))+'段の予告'
            elif tick == steps[-1]['after']:
                key, label = 'recovery', label+'・反撃の隙'
            else:
                for index, strike in enumerate(steps):
                    if tick == strike['first']:
                        key, label = STRIKE_KEYS[index], label+f'・{index+1}段目の発動'
                        break
        if key:
            scenes.capture(trip, key, label, move, tick)

    proof = replay(engine, spec, WORK, before_entry=before_entry, capture=capture)
    views = scenes.views[arena]
    assert set(views) == set(expected), (arena, set(views), set(expected))
    for index, key in enumerate(expected):
        views[key]['order'] = index
        part, = views[key]['parts']
        assert part['file'].startswith('field-packed/'+spec['art']+'-field-')
    return headings | proof


def build():
    scenes = FieldBattleScenes(WORK, pose_directory='field-packed/')
    trials = [spec for spec in read('content/field-boss-spawns.json')['fieldBosses']
              if any(edge.get('nightTotem') == 'return' for edge in nodes[spec['node']]['exits'])]
    assert len(trials) == 12
    engine = runtime()
    result = {spec['node']: replay_with_scenes(engine, spec, scenes) for spec in trials}
    scenes.write()
    (WORK/'route.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', 'utf8')


if __name__ == '__main__':
    build()
