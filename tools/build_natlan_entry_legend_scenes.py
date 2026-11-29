"""Follow earned routes into four Natlan surface encounters and capture live frames."""
import json
from collections import Counter

from field_battle_scenes import ROOT, FieldBattleScenes, read
from experience import LEVELS, RUNTIME_EXP
from runtime import runtime
from test_earned_night_trial_combat import HUB, defeat
from test_earned_nod_legend_phases import observe_moves
from test_earned_survey_itineraries import SurveyJourney, nodes, quests

WORK = ROOT/'work/natlan-entry-legend-scenes'
KEYS, CRYSTALS = 'natlan-rainbow-cave-keys', 'natlan-toyac-electro-crystals'
LEVEL_CASES = (
    ('legend-natlan_sappho', 112, ('nat-wp-72438',), None),
    ('legend-natlan_polychrome_tristars', 120, ('nat-wp-72432',), None),
    ('legend-natlan_balachko', 120, ('nat-wp-72422', 'sites-hunt-73160', 'toyac-rainbow-key-cave'), KEYS),
    ('legend-natlan_cocijo', 119, ('nat-wp-77772', 'toyac-electro-crystal-shore'), CRYSTALS),
)
STRIKES = ('first-strike', 'second-strike', 'third-strike')


def unlock_keys(trip, arena, cave):
    trip.confirm_lock(arena, '鍵を2本')
    trip.mark(KEYS, 2)
    trip.restore()
    trip.travel(cave)
    assert trip.state.story.quests[KEYS].count == 2
    trip.mark(KEYS, 3)
    assert trip.guide(arena)['status'] == 'blocked'
    trip.mark(KEYS, 4)
    assert trip.guide(arena)['status'] == 'ready'
    return dict(firstKeyRestored=True, keysBeforeOpening=2, grateOpened=True, locked=trip.locks)


def unlock_crystals(trip, arena, shore):
    trip.confirm_lock(arena, '電気水晶')
    objects = nodes[shore]['breakTargets']
    assert len(objects) == 3
    left = [p['entity'] for p in objects]

    def target(id):
        return next(e for e in trip.state.enemies.values() if e.id == id)

    first = target(left[0])
    trip.approach(first.x-40, first.y, CRYSTALS)
    trip.tick(18, trip.lua.table(attack=True))
    assert first.hp == 1 and '炎元素' in trip.state.storyNotice
    assert trip.state.story.quests[CRYSTALS].count == 0
    trip.act('swap')
    assert trip.state.active == 2 and trip.state.companion == 'amber'
    for index, id in enumerate(left):
        enemy = target(id)
        trip.approach(enemy.x-40, enemy.y, CRYSTALS)
        trip.tick(1, trip.inputs['right'])
        before = trip.totals(), trip.state.mora
        for _ in range(360):
            if enemy.hp == 0:
                break
            trip.act('skill1')
            trip.tick(1)
        assert enemy.hp == 0, id
        assert (trip.totals(), trip.state.mora) == before, id
        assert trip.guide(arena)['status'] == ('ready' if index == 2 else 'blocked')
        if index == 0:
            trip.restore()
            trip.travel(shore)
            assert not any(e.id == id and e.hp > 0 for e in trip.state.enemies.values())
            assert trip.state.story.quests[CRYSTALS].count == 0
    assert trip.state.story.quests[CRYSTALS].count == 1
    trip.act('swap')
    return dict(normalAttackRejected=True, firstCrystalRestored=True, destroyed=len(objects),
                noRewardsFromCrystals=True,
                elementalAttacker=trip.state.companion, locked=trip.locks)


def battle_scenes(trip, spec, slot, scenes, *, full_phase_cues=False):
    arena = spec['node']
    group = bool(spec.get('members'))
    elements = Counter(member['element'] for member in spec.get('members', ()))
    moves = spec['moves']
    primary = max(moves, key=lambda move: len(move['steps']))
    if spec.get('provokeOnly'):
        enemy = slot.enemy
        trip.approach(enemy.x-55, enemy.y, arena)
        trip.tick(150)
        assert slot.phase == 'available' and slot.enemy.hp == spec['hp']
        label = spec.get('provokeLabel', '演奏中・攻撃で挑戦')
        assert trip.frame().fieldBoss.label == label
        key = 'performance' if '演奏中' in label else 'waiting'
        scenes.capture(trip, key, label, 'idle', 0)
        for _ in range(60):
            if enemy.hp < spec['hp']:
                break
            trip.tick(1, trip.lua.table(attack=True))
        assert slot.phase in ('notice','combat') and enemy.hp > 0 and not enemy.noAutoTarget

    def capture(at, cast):
        move = next(m for m in moves if m['id'] == cast.move.id)
        if group:
            file_id = next(member for member in spec['members'] if member['entity'] == move['member'])
            assert cast.member.id == file_id['entity']
            # Keep direct links to the second strike consistent with other arenas.
            element = file_id['element']
            member_key = element if elements[element] == 1 else move['id'].lower()
            prefix = '' if move is primary else member_key+'-'
        else:
            prefix = 'signature-' if full_phase_cues and len(move['steps']) == 1 else ''
        title, tick = move['title'], cast.tick
        windows = move['steps']
        first = windows[0]['first']
        warning_due = tick == first-1 if group and full_phase_cues else tick < first
        key = label = None
        if len(windows) == 1 and not group:
            if tick == first:
                key, label = 'signature', title+'・発動'
            elif full_phase_cues and tick == first-1:
                key, label = prefix+'warning', title+'・予告'
            elif full_phase_cues and tick == windows[0]['after']:
                key, label = prefix+'recovery', title+'・反撃の隙'
        elif warning_due:
            key, label = prefix+'warning', title+'・予告'
        elif tick == windows[-1]['after']:
            key, label = prefix+'recovery', title+'・反撃の隙'
        else:
            for i, window in enumerate(windows):
                if tick == window['first']:
                    key, label = prefix+STRIKES[i], title+f'・{i+1}段目の発動'
                    break
        if key:
            scenes.capture(at, key, label, move['id'], tick)
            if group:
                attacker = next(p for p in scenes.views[arena][key]['parts']
                                if p['id'] == f"boss-{file_id['entity']}")
                assert attacker['file'].startswith('field-packed/'+file_id['art']+'-field-')
                if '-strike' in key:
                    assert '-field-strike-' in attacker['file']

    attacks = observe_moves(trip, slot, spec, capture, approach=not group)
    views = scenes.views[arena]
    if group:
        assert len(views) == sum(2+len(move['steps']) for move in moves)
        assert all(len(v['parts']) == len(spec['members']) for v in views.values())
    else:
        expected = sum(2+len(move['steps']) for move in moves) if full_phase_cues else 3+len(primary['steps'])
        assert len(views) == expected+int(bool(spec.get('provokeOnly')))
    return attacks


def defeat_encounter(trip, spec, slot, before, mora):
    split_hp = []
    if spec.get('members'):
        members = list(slot.enemy.fieldMembers.values())
        for i, member in enumerate(members, 1):
            defeat(trip, slot, before[2], target=member)
            split_hp.append([body.hp for body in members])
            assert sum(hp == 0 for hp in split_hp[-1]) == i
            if i < len(members):
                assert trip.totals() == before and trip.state.mora == mora
    else:
        defeat(trip, slot, before[2])
    return split_hp


def replay(engine, spec, source, path, quest, scenes, expected_level):
    trip = SurveyJourney(source.resolve(), engine, select_traveler=True)
    assert trip.state.progression.level == expected_level
    trip.warp(HUB)
    if quest:
        assert not trip.state.story.quests[quest]
        trip.act('story_accept:'+quest)
    if quest == CRYSTALS:
        trip.act('companion:amber')
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    arena, host = spec['node'], path[-1]
    trip.travel(host)
    gate = (unlock_keys(trip, arena, host) if quest == KEYS else
            unlock_crystals(trip, arena, host) if quest == CRYSTALS else None)
    assert trip.state.story.node == host and trip.state.active == 1
    checkpoint = trip.snapshot()
    resumed = trip.core.restore(trip.lua.table_from(checkpoint, recursive=True),12).story.node
    (WORK/f'{arena}-ready.json').write_text(json.dumps(checkpoint, ensure_ascii=False)+'\n', 'utf8')
    trip.travel(arena)
    assert trip.state.endgame.bosses[spec['id']] is None
    stats = dict(attack=trip.actor.atk, maxHp=trip.actor.maxhp)
    slot = trip.state.fieldSlots[spec['id']]
    before, mora = trip.totals(), trip.state.mora
    attacks = battle_scenes(trip, spec, slot, scenes)
    split_hp = defeat_encounter(trip, spec, slot, before, mora)
    xp = int(LEVELS[spec['level']-1]['normal_enemy_base_exp']*RUNTIME_EXP['roles']['field_boss']+.5)
    assert trip.totals() == (before[0]+1,before[1]+xp,before[2]) and trip.state.mora == mora+spec['mora']
    assert slot.phase == 'cleared'
    trip.travel(host)
    trip.warp(HUB)
    if quest:
        trip.report(quest)
    trip.restore()
    assert trip.state.endgame.bosses[spec['id']].clears == 1
    if quest:
        assert trip.state.story.quests[quest].status == 'complete'
    print(spec['name'],list(attacks),len(scenes.views[arena]),'clear restored',flush=True)
    return dict(route=[resumed,*path,arena],entryWarp=path[0],saveKey=arena,
                source=source.relative_to(ROOT).as_posix(),sourceSha256=trip.source,
                playerLevel=expected_level,bossLevel=spec['level'],stats=stats,moves=attacks,gate=gate,
                xp=xp,mora=spec['mora'],restoredClears=1,reports=trip.reports,
                **({'hpAfterEachDefeat':split_hp} if split_hp else {}))


def build():
    scenes = FieldBattleScenes(WORK, pose_directory='field-packed/')
    data = {spec['id']: spec for spec in read('content/field-boss-spawns.json')['fieldBosses']}
    engine = runtime()
    rows = {}
    for id, level, path, quest in LEVEL_CASES:
        source = (ROOT/'work/atocpan-boss-scenes/iansan-complete.json' if level == 112 else
                  ROOT/f'work/earned-natlan-port/lv{level}.json')
        spec = data[id]
        rows[spec['node']] = replay(engine,spec,source,path,quest,scenes,level)
    scenes.write()
    (WORK/'route.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n','utf8')


if __name__ == '__main__':
    build()
