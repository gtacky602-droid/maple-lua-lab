"""Play the late game using the equipment and records earned from the Lv1 route."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

from experience import LEVELS
from runtime import HUNT_PACE_TRIALS, ROOT, native, runtime
from savegame import validate_save
from tools.waypoint_test import TrailWalk
from tools.regional_side_replay import campaign_output_root, SIDE_REPLAY_ENV, all_regional_sides


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf8'))


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--replay', action='store_true', help='Regenerate the upstream Lv160 checkpoint')
parser.add_argument('--all-regional-sides', action='store_true', help='Replay all 40 regional side quests')
parser.add_argument('--draft-balance', action='store_true', help='Continue the draft field balance profile')
parser.add_argument('--checkpoint-165', action='store_true', help='Stop after earning the Lv165 checkpoint')
parser.add_argument('--after-revisits',action='store_true',help='Continue the adventure with the regional side stories')
parser.add_argument('--pace-audit', choices=('direct', 'stopover'),
                    help='Measure the Lv160–200 route from the earned Lv160 checkpoint')
parser.add_argument('--checkpoint-source', type=Path, help='Continue the full route from this earned Lv160 save')
parser.add_argument('--audit-dir', type=Path, help='Keep an alternate checkpoint replay separate from standard evidence')
parser.add_argument('--hunt-pace-trial', choices=HUNT_PACE_TRIALS, help='Keep using the selected hunt trial')
earned = parser.add_mutually_exclusive_group()
earned.add_argument('--light-source', type=Path, help='Continue the earned Lv160 light quests and reach the ice shelf')
earned.add_argument('--echo-source', type=Path, help='Continue the earned Lv165 ice shelf save to the steam channel')
earned.add_argument('--seven-source', type=Path, help='Continue the earned Lv170 echo save to the frozen mine entrance')
earned.add_argument('--goal-source', type=Path, help='Continue the earned Lv180 gear goal save to Dawn Crystal Ridge')
earned.add_argument('--cap-source', type=Path, help='Continue the earned Lv190 ridge save through the level cap')
options = parser.parse_args()
if options.all_regional_sides:
    if not options.replay or any((options.after_revisits, options.draft_balance, options.pace_audit,
                                  options.checkpoint_165, options.light_source, options.echo_source,
                                  options.seven_source, options.goal_source, options.cap_source)):
        parser.error('--all-regional-sides requires the full standard --replay')
    os.environ[SIDE_REPLAY_ENV] = '1'
run_root = campaign_output_root(ROOT)
earned_source = options.cap_source or options.goal_source or options.seven_source or options.echo_source or options.light_source
if options.after_revisits and options.draft_balance:
    parser.error('The revisit route uses standard balance')
if earned_source and (options.replay or options.after_revisits or options.draft_balance):
    parser.error('The earned route supplies its own standard-balance save')
if options.pace_audit and (earned_source or options.replay or options.after_revisits
                           or options.draft_balance or options.checkpoint_165):
    parser.error('Pace audit uses an existing standard Lv160 checkpoint and plays to Lv200')
if bool(options.checkpoint_source) != bool(options.audit_dir) or (options.audit_dir and not options.pace_audit):
    parser.error('Alternate checkpoint audits require --checkpoint-source, --audit-dir and --pace-audit')
if options.hunt_pace_trial and not options.audit_dir:
    parser.error('--hunt-pace-trial requires an audit directory')
draft = options.draft_balance
suffix = '-after-revisits' if options.after_revisits else '-draft' if draft else ''
if options.replay:
    command = [sys.executable, str(ROOT / 'test_snez_fresh_route.py')]
    if draft:
        command.append('--draft-balance')
    if options.after_revisits:
        command.append('--after-revisits')
    subprocess.run(command, stdout=subprocess.DEVNULL, check=True)

station, snow, town = 'white-pass-station', 'snezhnaya-hub', 'mond-town'
chain = [
    station, 'aurora-ice-cut', 'aurora-ice-shelf', 'aurora-steam-channel', 'aurora-mineral-terraces',
    'dawn-vein-mine', 'dawn-vein-deep', 'dawn-glass-ridge', 'dawn-glass-divide', 'dawn-crystal-field',
]
if options.cap_source:
    work_name, start_nodes, start_level, hunts = 'earned-aurora-cap', (station, chain[7]), 190, (7, 8)
elif options.goal_source:
    work_name, start_nodes, start_level, hunts = 'earned-postgame-goal', (station, town, chain[5]), 180, (5, 6)
elif options.seven_source:
    work_name, start_nodes, start_level, hunts = 'earned-seven-strike', (station, snow, chain[3]), 170, (3, 4)
elif options.echo_source:
    work_name, start_nodes, start_level, hunts = 'earned-light-echo', (station, chain[2]), 165, (2,)
elif options.light_source:
    work_name, start_nodes, start_level, hunts = 'earned-light-aurora-shelf', (station, town), 160, (1,)
else:
    work_name, start_nodes, start_level, hunts = 'cap-fresh-route' + suffix, (station,), 160, ()
if options.pace_audit:
    work_name = 'campaign-pace-cadence/' + options.pace_audit
work = options.audit_dir or run_root / 'work' / work_name
work.mkdir(parents=True, exist_ok=True)
source_file = run_root/'evidence/snez-revisit-save.json' if options.after_revisits else run_root / 'work' / ('snez-fresh-route' + suffix) / 'white-pass-save.json'
source=(options.checkpoint_source or earned_source or source_file).read_bytes()
initial = validate_save(json.loads(source))
assert initial['story']['node'] in start_nodes
assert initial['progression']['level'] == start_level
assert initial['story']['quests']['white-pass-summit']['status'] == 'complete'
release, branch, echo, seven, personal = ('growth-' + key for key in
    ('light-release', 'branch-visit', 'light-echo', 'seven-strike', 'next-goal'))
exits = {n['id']: n['exits'] for n in read('content/story-graph.json')['nodes']}
edges = {(id, e['to']): e for id, gates in exits.items() for e in gates}
lua, core = runtime(draft_balance=draft, hunt_pace_trial=options.hunt_pace_trial)
idle = lua.table()
advance = lua.eval('''function(C,s,n,input)
    for _=1,n do C.step(s,1/60,input) end
end''')
farm = lua.eval('''function(C,s,target,n,input,draft)
    local start=s.story.node
    for i=1,n do
        C.step(s,1/60,input)
        if s.progression.level>=target or s.story.node~=start
            or s.actors[s.active].hp<80 or draft and s.actors[1].hp<80
            or #s.inventory.ground>=15 then return i end
    end
    return n
end''')
progression = dict(hunts=[], milestones=[], equipment=[], rests=0, inventoryStops=0)
original_items = {item['id'] for item in initial['inventory']['items']}
state = core.restore(lua.table_from(initial, recursive=True), 12)
trail = TrailWalk(lua, core, state, edges, exits)
attack = lua.table_from({'attack': True})
elapsed_before_restore = 0
activity = {name: 0 for name in ('hunt', 'travel', 'growth', 'equipment', 'stopover')}


def elapsed_seconds():
    return elapsed_before_restore + state.t


@contextmanager
def count_time(kind):
    if not options.pace_audit:
        yield
        return
    started, assigned = elapsed_seconds(), sum(activity.values())
    yield
    activity[kind] += elapsed_seconds() - started - (sum(activity.values()) - assigned)


def act(command):
    core.action(state, command)


def tick(n, controls=idle):
    advance(core, state, n, controls)


@count_time('travel')
def near(x, y=480):
    trail.approach(x, y, 'late-game route')


@count_time('travel')
def cross(*nodes):
    for node in nodes:
        trail.cross(node)


@count_time('travel')
def fast(node):
    if state.story.node != node:
        act('story_fast:' + node)
    assert state.story.node == node, (node, state.storyNotice)


def select_actor(owner):
    if state.active != owner:
        tick(26)
        act('swap')
        tick(26)
    assert state.active == owner


def traveler():
    select_actor(1)


def toggle_auto(value):
    if bool(state.auto) != value:
        act('auto')


def frame():
    return core.frame(state, 'sprite', 'legacy')


def save(name):
    data = validate_save(native(core.checkpoint(state)))
    (work / (name + '.json')).write_text(json.dumps(data, ensure_ascii=False) + '\n', encoding='utf8')
    return data


def write_progress(label):
    p = state.progression
    row = dict(id=label, node=state.story.node, level=p.level, exp=p.total, kills=state.kills,
               seconds=round(elapsed_seconds(), 2))
    if options.pace_audit:
        row['activitySeconds'] = {name: round(value, 2) for name, value in activity.items()}
        row['otherSeconds'] = round(elapsed_seconds()-sum(activity.values()), 2)
        row['questXp'] = p.questXp-initial['progression']['questXp']
        row['killXp'] = p.killXp-initial['progression']['killXp']
    progression['milestones'].append(row)
    print(row, flush=True)


def route_checkpoint():
    assert state.story.node == station
    save('route-save')
    (work / 'route-progress.json').write_text(json.dumps(progression, ensure_ascii=False), encoding='utf8')


def accept(id):
    act('story_accept:' + id)
    assert state.story.quests[id] is not None, (id, state.storyNotice)


def report(id):
    act('story_report:' + id)
    q = state.story.quests[id]
    assert q and q.status == 'complete' and q.cycles == 1, (id, q and q.count, state.storyNotice)
    before = state.progression.questXp
    act('story_report:' + id)
    assert state.progression.questXp == before


@count_time('equipment')
def renew_equipment():
    items = list(state.inventory['items'].values())
    for slot in (1, 2):
        for owner in (1, 2):
            def equipped(item):
                return item.owner == owner and (owner == 1 or item.companionId == state.companion)
            current = next((item for item in items if item.slot == slot and equipped(item)), None)
            target_set = current.setId if current is not None else state.inventory.targetSet
            candidates = [item for item in items if item.slot == slot and item.owner == 0
                          and item.setId == target_set and not item.locked]
            best = max(candidates, key=core.artifactStats, default=current)
            if best is None:
                continue
            before = core.artifactStats(current) if current is not None else 0
            after = core.artifactStats(best)
            if after <= before:
                continue
            select_actor(owner)
            act('artifact_equip:' + str(best.id))
            assert equipped(best)
            progression['equipment'].append(dict(level=state.progression.level, slot=slot, actor=owner,
                                                oldMain=before, newMain=after, itemLv=best.itemLv, item=best.id))
    traveler()


@count_time('equipment')
def resupply():
    toggle_auto(False)
    fast(station)
    if not earned_source:
        renew_equipment()
    items = list(state.inventory['items'].values())
    spare = sorted((item for item in items if item.owner == 0 and not item.locked),
                   key=lambda item: (bool(earned_source and item.id in original_items),
                                     item.rarity, item.itemLv, item.id))
    capacity = len(items)+len(state.inventory.ground)-80 if earned_source else len(items)-55
    for item in spare[:max(0, capacity)]:
        act('artifact_sell:' + str(item.id))
    act('artifact_recover')
    assert not len(state.inventory.ground) and core.canAttack(state)
    if not earned_source:
        renew_equipment()


def enter(index):
    fast(station)
    cross(*chain[1:index+1])


def assert_locked(destination, level):
    edge = edges[state.story.node, destination]
    near(edge['x'], edge.get('y', 480))
    portal = frame().storyNearbyPortal
    assert portal.to == destination and not portal.available and portal.level == level


def hunt(index, level):
    stage = chain[index]
    enter(index)
    assert_locked(chain[index+1], level)
    start_xp, start_kills, start_time = state.progression.killXp, state.kills, state.t
    work_ticks = auto_kills = 0
    for attempt in range(320):
        if state.progression.level >= level:
            break
        near(265)
        before = state.kills
        toggle_auto(True)
        with count_time('hunt'):
            work_ticks += farm(core, state, level, 5400, idle, draft)
        auto_kills += state.kills-before
        toggle_auto(False)
        if state.progression.level >= level:
            break
        hp_stop = state.story.node != stage or any(a.hp < 120 for a in state.actors.values())
        item_stop = len(state.inventory.ground) >= 15 or not core.canAttack(state)
        if hp_stop or item_stop:
            progression['rests'] += int(hp_stop)
            progression['inventoryStops'] += int(item_stop)
            resupply()
            cross(*chain[1:index+1])
        elif state.kills == before:
            cross(chain[index-1],stage)
        if attempt % 80 == 79:
            print(stage, 'progress', state.progression.level, state.kills-start_kills, flush=True)
    assert state.progression.level == level, (stage, state.progression.level, level)
    progression['hunts'].append(dict(node=stage, toLevel=level, kills=state.kills-start_kills,
                                    exp=state.progression.killXp-start_xp, autoKills=auto_kills,
                                    autoSeconds=round(work_ticks/60,2),
                                    seconds=round(state.t-start_time,2)))
    write_progress('lv'+str(level))
    cross(chain[index+1])
    fast(station)


def configure(*skills):
    slots = [[skill] for skill in skills] + [[] for _ in range(8-len(skills))]
    assert core.configure(state, lua.table_from(slots, recursive=True))[0]


def charge():
    traveler()
    if state.gauge >= 100:
        return
    toggle_auto(True)
    for _ in range(120):
        tick(10)
        if state.gauge >= 100:
            break
    toggle_auto(False)
    assert state.gauge >= 100, (state.story.node, state.gauge)


def battle_site():
    near(300)
    traveler()
    charge()
    tick(48)


def use_light():
    act('light')
    assert state.actors[1].light > 11 and state.gauge < 60
    tick(23)


@count_time('growth')
def learn_release():
    fast(town)
    accept(release)
    accept(branch)
    enter(1)
    charge()
    use_light()
    for _ in range(4):
        foe = next(e for e in state.enemies.values() if e.hp > 0 and e.y >= 475)
        near(max(20, foe.x - 50))
        tick(2, trail.inputs['right'])
        tick(21, attack)
        if state.story.growth['light-normal']:
            break
    assert state.story.growth['light-normal'], (trail.actor.x, state.gauge)
    fast(town)
    report(release)
    if options.light_source:
        act('hold_ally_fire')
    cross('mond-road', 'mond-border', 'dragonspine-camp', 'dragonspine-depth')
    near(540)
    assert frame().growthBranchObserve or state.story.quests[branch].count == 1
    if state.story.quests[branch].count == 0:
        act('story_collect')
    if options.light_source:
        assert '地形を記録' in state.storyNotice
        act('hold_ally_fire')
    fast(town)
    report(branch)
    fast(station)
    write_progress('release-and-exploration')


@count_time('growth')
def learn_echo():
    assert state.story.quests[echo] is None and core.growthSkillCondition(state, 'SK59') is True
    configure('SK09', 'SK59')
    enter(3)
    battle_site()
    tick(2, trail.inputs['right'])
    use_light()
    act('slot1')
    tick(42)
    assert state.echoSource is not None and state.echoSource.cast.key == 'SK09'
    near(980)
    tick(2, trail.inputs['right'])
    act('slot2')
    tick(45)
    assert state.story.growth['light-echo'], (trail.actor.x, state.skillNotice)
    fast(snow)
    accept(echo)
    report(echo)
    fast(station)
    configure('SK01', 'SK02')
    write_progress('live-light-echo')


@count_time('growth')
def learn_seven():
    assert state.story.quests[seven] is None and core.growthSkillCondition(state, 'SK60') is True
    configure('SK01', 'SK02', 'SK60')
    enter(5)
    battle_site()
    before = state.damage
    act('slot3')
    tick(1)
    assert state.gauge < 6 and state.ultimate
    tick(179)
    assert state.damage > before and not state.ultimate and state.story.growth['seven-strike']
    fast(snow)
    accept(seven)
    report(seven)
    fast(station)
    configure('SK01', 'SK02')
    write_progress('live-seven-strike')


def gear_goal():
    fast(town)
    accept(personal)
    act('endgame_goal:gear')
    assert state.story.quests[personal].count == 1
    renew_equipment()
    if state.story.quests[personal].count == 2:
        report(personal)
    fast(station)

@count_time('stopover')
def finish_ochkanatlan():
    from test_earned_branch_quests import Journey
    from test_earned_highland_quests import ochkanatlan

    global state, elapsed_before_restore
    assert state.returns == 0
    save('before-stopover')
    before = elapsed_seconds()
    trip = Journey(work/'before-stopover.json', (lua, core), select_traveler=True)
    proof = ochkanatlan(trip)
    trip.warp(station)
    state = trail.state = trip.state
    elapsed_before_restore = before + trip.elapsed_seconds - state.t
    assert state.progression.level == 185 and not state.returns
    save('after-stopover')
    progression['stopover'] = proof | {'seconds': round(trip.elapsed_seconds, 2)}


def record_cap_hunt():
    assert state.progression.level == 200 and state.progression.xp == 0
    assert state.progression.total >= LEVELS[199]['maple_reference_total_exp_to_reach']
    enter(9)
    near(265)
    p = state.progression
    before = dict(total=p.total, base=p.baseXp, overflow=p.overflowXp, killXp=p.killXp, kills=state.kills)
    toggle_auto(True)
    ticks = farm(core, state, 201, 3600, idle, draft)
    toggle_auto(False)
    delta = p.total-before['total']
    assert p.level == 200 and p.xp == 0 and delta > 0
    assert p.baseXp-before['base']==p.overflowXp-before['overflow']==p.killXp-before['killXp']==delta
    field_save = save('cap-field-save')
    fast(station)
    return field_save, dict(node=chain[-1], kills=state.kills-before['kills'], extraExp=delta,
                            seconds=round(ticks/60,2), overflow=p.overflowXp, restored=True)


assert (core.growthSkillCondition(state, 'SK59') is True) == (start_level >= 170)
assert (core.growthSkillCondition(state, 'SK60') is True) == (start_level >= 180)
if earned_source:
    prior = {id:q for id,q in initial['story']['quests'].items() if q['status']=='complete'}
    if options.cap_source or options.goal_source:
        assert initial['story']['visited'][chain[5]] and seven in prior and personal in prior
        assert initial['endgame']['goal']=='gear'
        upgraded_atk = state.actors[1].atk
    elif options.seven_source:
        assert initial['story']['visited'][chain[3]] and echo in prior and seven not in prior
    elif options.echo_source:
        assert initial['story']['visited'][chain[2]] and echo not in prior
    if options.light_source and (release not in prior or branch not in prior):
        assert release not in prior and branch not in prior
        learn_release()
        save('lua-light-reports')
    for index in hunts:
        level = 160+5*index
        hunt(index,level)
        checkpoint = save(f'lv{level}-save')
    resumed = core.restore(lua.table_from(checkpoint,recursive=True),12)
    assert resumed.story.node==station and resumed.progression.level==level
    assert resumed.story.quests[release].status==resumed.story.quests[branch].status=='complete'
    assert core.equippedWeapon(resumed,'traveler')=='SW07' and resumed.companion==initial['companion']
    assert all(checkpoint['story']['quests'][id]==q for id,q in prior.items())
    kept={item['id'] for item in checkpoint['inventory']['items']}
    assert all(item['id'] in kept for item in initial['inventory']['items'] if item['owner'] or item.get('locked'))
    assert state.returns==0
    assert resumed.story.visited[chain[index+1]]
    progression.update(sourceSha256=sha256(source).hexdigest(),level=resumed.progression.level,
                       priorQuests=len(prior),inventoryKept=len(kept&original_items),
                       weapon='SW07',companion=resumed.companion,wipes=state.returns)
    if options.cap_source:
        assert resumed.story.visited[chain[8]]
        assert resumed.actors[1].atk==upgraded_atk
        cap_field_save, cap_run = record_cap_hunt()
        after = save('lua-after-overflow')
        returned = core.restore(lua.table_from(after,recursive=True),12)
        roundtrip = validate_save(native(core.checkpoint(returned)))
        assert after['progression']==roundtrip['progression']==cap_field_save['progression']
        assert after['inventory']==roundtrip['inventory'] and after['weapons']==roundtrip['weapons']
        assert roundtrip['story']['quests']==checkpoint['story']['quests'] and state.returns==0
        progression.update(travelerAttack=upgraded_atk, cap=cap_run)
    elif options.goal_source:
        assert resumed.story.visited[chain[6]]
        assert resumed.actors[1].atk==upgraded_atk
        progression.update(deepMineEntered=True, ridgeEntered=True, travelerAttack=upgraded_atk)
    elif options.seven_source:
        assert core.growthSkillCondition(resumed,'SK60') is True
        assert resumed.story.visited[chain[4]]
        progression.update(terracesEntered=True, mineEntered=True, sevenUnlocked=True)
    elif options.echo_source:
        assert core.growthSkillCondition(resumed,'SK59') is True
        assert core.growthSkillCondition(resumed,'SK60')[0] is False
        progression.update(channelEntered=True, echoUnlocked=True)
    else:
        progression['shelfEntered'] = True
    (work/'lua.json').write_text(json.dumps(progression,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    sys.exit(0)

resupply()
learn_release()
if not options.checkpoint_165:
    route_checkpoint()

for index, level in enumerate(range(165, 201, 5), start=1):
    if state.progression.level < level:
        hunt(index, level)
        if level == 165:
            save('lv165-save')
            if options.checkpoint_165:
                sys.exit(0)
        elif level == 170:
            assert core.growthSkillCondition(state,'SK60')[0] is False
            learn_echo()
        elif level == 180:
            learn_seven()
            gear_goal()
            save('lv180-save')
        elif level == 185 and options.pace_audit == 'stopover':
            finish_ochkanatlan()
            write_progress('ochkanatlan')
        if level > 180 and state.story.quests[personal].status != 'complete':
            fast(town)
            renew_equipment()
            if state.story.quests[personal].count == 2:
                report(personal)
            fast(station)
        route_checkpoint()

cap_field_save, cap_run = record_cap_hunt()
p = state.progression
cap = save('lv200-save')
restored = core.restore(lua.table_from(cap, recursive=True), 12)
roundtrip = validate_save(native(core.checkpoint(restored)))
assert roundtrip['progression'] == cap['progression'] and roundtrip['inventory'] == cap['inventory']
assert roundtrip['story']['quests'] == cap['story']['quests']
assert roundtrip.get('weapons') == cap.get('weapons')
assert cap_field_save['progression'] == cap['progression']
expected = [release, branch, echo, seven, personal]
assert all(roundtrip['story']['quests'][id]['status']=='complete' for id in expected), expected
progression.update(
    method='Earned Lv160 checkpoint from Lv1. Normal travel, optional growth quests, field skills, and auto battle.',
    sourceSha256=sha256(source).hexdigest(), startingLevel=160, endLevel=p.level,
    totalExp=p.total, kills=state.kills-initial['kills'],
    partyWipes=state.returns, growthQuests=expected,
    cap=cap_run,
)
write_progress('lv200-post-cap')
if draft:
    progression['draftBalance'] = True
if options.after_revisits or options.pace_audit:
    for id,record in initial['story']['quests'].items():
        if record['status']=='complete':
            assert roundtrip['story']['quests'][id]==record
if options.after_revisits:
    progression['sourceSha256']=sha256(source.replace(b'\r\n',b'\n')).hexdigest()
    (run_root/'evidence/cap-revisit-save.json').write_bytes((json.dumps(cap,ensure_ascii=False,sort_keys=True)+'\n').encode('utf8'))
if options.pace_audit:
    stopover_reports = progression.get('stopover', {}).get('restoredReports', ())
    assert len(stopover_reports) == (3 if options.pace_audit == 'stopover' else 0)
    assert all(roundtrip['story']['quests'][id]['cycles'] == 1 for id in stopover_reports)
if options.audit_dir:
    assert roundtrip['endgame'] == cap['endgame']
    progression.update(profile=options.hunt_pace_trial or 'standard',
                       saveSha256=sha256((work/'lv200-save.json').read_bytes()).hexdigest())
output = work/'pace.json' if options.pace_audit else run_root/'evidence'/f'cap-fresh-route{suffix}.json'
output.write_text(
    json.dumps(progression,ensure_ascii=False,indent=2)+'\n',encoding='utf8')

if options.replay and not draft and not options.after_revisits:
    from tools.standard_replay_report import record_standard_replay
    command = 'python test_cap_fresh_route.py --replay'
    if all_regional_sides():
        command += ' --all-regional-sides'
    record_standard_replay(ROOT, command, artifact_root=run_root)
