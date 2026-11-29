"""Play Natlan from the checkpoint earned by the preceding fresh route."""

from argparse import ArgumentParser
from hashlib import sha256
import json
import subprocess
import sys
from math import ceil
from pathlib import Path

from experience import LEVELS, RUNTIME_EXP
from runtime import HUNT_PACE_TRIALS, ROOT, native, runtime
from savegame import validate_save
from tools.hunt_pace_checkpoints import write_checkpoint
from tools.ridge_watch_test import earn_ridge_watch_pair
from tools.waypoint_test import TrailWalk
from tools.regional_side_replay import campaign_output_root, replay_regional_sides

def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf8'))


parser = ArgumentParser(description=__doc__)
parser.add_argument('--draft-gear', choices=('carried', 'empty', 'empty-late-refresh'),
                    help='Use the existing Lv100 checkpoint; start with carried gear or an empty bag')
parser.add_argument('--checkpoint', action='store_true', help='Use the existing earned Lv100 checkpoint')
parser.add_argument('--after-revisits', action='store_true', help='Continue the earned eight-quest Fontaine adventure')
parser.add_argument('--earned-start', type=Path, help='Continue the Lv111 save after the Natlan festival quests')
parser.add_argument('--output-root', type=Path, help='Write route artifacts under this directory')
parser.add_argument('--hunt-audit', type=Path, help='Write earned hunt entry checkpoints using the saved standard Lv100 route')
parser.add_argument('--hunt-pace-trial', choices=HUNT_PACE_TRIALS, help='Replay with the selected hunting trial into the audit folder')
args = parser.parse_args()
source_root = campaign_output_root(ROOT)
run_root = args.output_root.resolve() if args.output_root else source_root
(run_root / 'evidence').mkdir(parents=True, exist_ok=True)
if args.earned_start and (args.checkpoint or args.after_revisits or args.draft_gear or args.hunt_audit):
    parser.error('--earned-start selects its own standard-balance checkpoint')
if args.after_revisits and args.draft_gear:
    parser.error('The earned revisits route uses the carried inventory and standard balance')
if args.hunt_audit and (args.after_revisits or args.draft_gear):
    parser.error('Hunt audit uses the standard campaign route')
if args.hunt_pace_trial and not args.hunt_audit:
    parser.error('--hunt-pace-trial requires an audit output folder')
draft = args.draft_gear is not None
empty_start = args.draft_gear in ('empty', 'empty-late-refresh')

hub = 'natlan-hub'
suffix = '-after-revisits' if args.after_revisits else f'-draft-{args.draft_gear}' if draft else ''
work = args.hunt_audit or run_root / 'work' / ('earned-natlan-port' if args.earned_start else 'natlan-fresh-route' + suffix)
work.mkdir(parents=True, exist_ok=True)
if not (draft or args.after_revisits or args.checkpoint or args.earned_start or args.hunt_audit):
    subprocess.run([sys.executable, str(ROOT / 'test_fontaine_fresh_route.py')], stdout=subprocess.DEVNULL, check=True)
source_file = args.earned_start or source_root / (
    'evidence/fontaine-revisit-save.json' if args.after_revisits else 'work/fontaine-fresh-route/natlan-save.json')
source = source_file.read_bytes()
checkpoint = validate_save(json.loads(source))
assert checkpoint['story']['node'] == hub and checkpoint['progression']['level'] == (111 if args.earned_start else 100)
chapter_quests = ('natlan-ridge-flag', 'natlan-two-trials', 'natlan-sunset-duel',
                  'natlan-kachina-charms', 'natlan-mualani-surf', 'natlan-kinich-ambush')
if args.earned_start:
    chapter_quests += ('natlan-xilonen-springs', 'natlan-iansan-self-test')
    assert all(checkpoint['story']['quests'][id]['status'] == 'complete' for id in chapter_quests)
    carried_ids = {item['id'] for item in checkpoint['inventory']['items']} | {
        drop['item']['id'] for drop in checkpoint['inventory']['ground']}
if empty_start:
    checkpoint['inventory']['items'] = []
    checkpoint['inventory']['ground'] = []

graph = read('content/story-graph.json')
nodes = {node['id']: node for node in graph['nodes']}
exits = {id: node['exits'] for id, node in nodes.items()}
edges = {(id, edge['to']): edge for id, gates in exits.items() for edge in gates}
lua, core = runtime(draft_balance=draft,hunt_pace_trial=args.hunt_pace_trial)
state = core.restore(lua.table_from(checkpoint, recursive=True), 12)
started_at = state.t
trail = TrailWalk(lua, core, state, edges, exits)
attack = {dx: lua.table_from(dict(left=dx < 0, right=dx > 0, attack=True)) for dx in (-1, 0, 1)}
jump_attack = lua.table_from(dict(attack=True, jump=True))
jump_right = lua.table_from(dict(right=True, jump=True))
farm = lua.eval('''function(core, state, level, controls, draft)
    for elapsed=1,4500 do
        core.step(state, 1/60, controls)
        if state.progression.level >= level or state.actors[state.active].hp < 65
                or draft and state.actors[1].hp < 65
                or #state.inventory.ground >= 12 then
            return elapsed
        end
    end
    return 4500
end''')
milestones = []


def act(key):
    core.action(state, key)


def frame():
    return core.frame(state, 'sprite', 'legacy')


def cross(*destinations):
    for destination in destinations:
        trail.cross(destination)


def near(x, y=480):
    trail.approach(x, y, 'quest objective')


def collect(x, y=480, key='story_collect'):
    near(x, y)
    act(key)


def accept(id):
    act('story_accept:' + id)
    quest = state.story.quests[id]
    assert quest.status == 'active', (id, state.storyNotice)
    return quest


def mark(id):
    p = state.progression
    row = dict(id=id, seconds=round(state.t, 2), level=p.level, total=p.total, questXp=p.questXp,
               killXp=p.killXp, kills=state.kills)
    milestones.append(row)
    print(id, p.level, p.total, flush=True)


level_guides = []


def record_level_guide(target, level, hunt):
    act('world_map_focus:' + target)
    guide = frame().worldMap.guide
    assert guide.status == 'blocked' and guide.requiredLevel == level and guide.levelHunt.id == hunt
    assert guide.levelExpRemaining == core.expRemainingToLevel(state, level)
    level_guides.append(dict(target=target, atLevel=state.progression.level, level=level,
                             remainingExp=guide.levelExpRemaining, hunt=hunt))
    act('world_map_close')


def report(id):
    act('story_report:' + id)
    quest = state.story.quests[id]
    assert quest.status == 'complete' and quest.cycles == 1, (id, quest.count, state.storyNotice)
    mark(id)


def fight(cleared, approach):
    near(*approach)
    for _ in range(1600):
        if cleared():
            return
        actor = trail.actor
        assert actor.hp > 0, (state.story.node, actor.hp, state.returns)
        enemies = [enemy for enemy in state.enemies.values() if enemy.hp > 0]
        target = min(enemies, key=lambda enemy: abs(enemy.x - actor.x) + abs(enemy.y - actor.y))
        dx = 0 if abs(actor.x - target.x) < 30 else (-1 if actor.x > target.x else 1)
        if dx == 0 and target.y < actor.y - 35:
            act('jump')
            controls = jump_attack
        else:
            controls = attack[dx]
        core.step(state, 1 / 60, controls)
    raise AssertionError((state.story.node, native(trail.actor), state.storyNotice))


def tick(number=1, controls=trail.idle):
    for _ in range(number):
        core.step(state, 1 / 60, controls)


def wait(predicate, ticks=1000, controls=trail.idle):
    for _ in range(ticks):
        if predicate():
            return
        tick(1, controls)
    raise AssertionError((state.story.node, trail.actor.x, trail.actor.y, state.storyNotice))


def jump_to(x, y):
    act('jump')
    for _ in range(100):
        actor = trail.actor
        if actor.ground and actor.y == y and abs(actor.x - x) < 9:
            return
        tick(1, jump_right if actor.x < x - 5 else trail.inputs['jump'])
    raise AssertionError((state.story.node, trail.actor.x, trail.actor.y, x, y, state.storyNotice))


def equipment_snapshot():
    return dict(atk=state.actors[1].atk, hp=state.actors[1].maxhp, mora=state.mora,
                ownedArtifacts=len(state.inventory['items']),
                wornArtifacts=sum(item.owner == 1 for item in state.inventory['items'].values()),
                sword=core.equippedWeapon(state, 'traveler'))


if draft or args.after_revisits:
    act('weapon_equip:traveler:SW05')
    assert core.equippedWeapon(state, 'traveler') == 'SW05'
    if args.draft_gear == 'carried' or args.after_revisits:
        act('artifact_fill_basics')
        assert equipment_snapshot()['wornArtifacts'] == 2
    arrival_equipment = equipment_snapshot()

if not args.earned_start:
    first, staging, slope, cleft, summit = (
        'natlan-ridge-flag', 'natlan-flag-staging', 'natlan-flag-slope', 'natlan-flag-cleft', 'natlan-flag-summit',
    )
    quest = accept(first)
    cross(staging)
    collect(382)
    cross(slope)
    collect(445)
    near(842, 391)
    collect(1445, 391)
    cross(cleft)
    collect(750, 391)
    wait(lambda: quest.count == 4)
    assert any(p.raceBridge for p in state.platforms.values())
    cross(summit)
    collect(1105, 390)
    cross(hub)
    report(first)

    second, steps, high, river, turn, meet = (
        'natlan-two-trials', 'natlan-high-trial-steps', 'natlan-high-trial-field',
        'natlan-river-float-run', 'natlan-river-turn-basin', 'natlan-duel-entry',
    )
    quest = accept(second)
    cross(summit)
    collect(795, 390)
    cross(steps)
    collect(522, 391)
    near(900, 302)
    collect(1044, 302)
    cross(high)
    fight(lambda: quest.pathProgress.high.count == 3, (300, 480))
    collect(1534, 390)
    cross(summit, river)
    collect(252)
    near(388)
    raft = state.riverDecks[1].platform
    wait(lambda: raft.x == 340)
    jump_to(388, 430)
    wait(lambda: raft.x == 914)
    jump_to(1117, 480)
    fight(lambda: quest.pathProgress.water.count == 2, (1125, 480))
    cross(turn)
    near(397)
    jump_to(478, 411)
    jump_to(646, 390)
    wait(lambda: trail.actor.x >= 846, controls=trail.inputs['right'])
    wait(lambda: trail.actor.ground and trail.actor.y == 411)
    raft = state.riverDecks[1].platform
    wait(lambda: 785 < raft.x < 805 and (state.t - state.storyEnteredAt) % 12.8 < 6.4)
    wait(lambda: trail.actor.x >= 906, controls=trail.inputs['right'])
    wait(lambda: trail.actor.ground and trail.actor.y == 435, ticks=120)
    wait(lambda: raft.x == 1070)
    jump_to(1270, 480)
    fight(lambda: quest.pathProgress.water.count == 3, (1250, 480))
    collect(1480)
    assert quest.pathProgress.high.count == quest.pathProgress.water.count == 4
    cross(summit, meet)
    collect(431)
    collect(847, 390)
    cross(hub)
    report(second)

    third, review, arena, rostrum = (
        'natlan-sunset-duel', 'natlan-sunset-review', 'natlan-sunset-arena', 'natlan-sunset-rostrum',
    )
    quest = accept(third)
    cross(meet)
    collect(418)
    cross(review)
    collect(801, 390)
    cross(arena)
    near(650, 390)
    fight(lambda: quest.count >= 3, (650, 390))
    collect(1408)
    cross(rostrum)
    collect(853, 390)
    cross(hub)
    if args.after_revisits:
        forge_seed=validate_save(native(core.checkpoint(state)))
        (run_root/'evidence/natlan-forge-access-save.json').write_bytes((json.dumps(forge_seed,ensure_ascii=False,sort_keys=True)+'\n').encode())
    report(third)

    kachina, charms = 'natlan-kachina-charms', 'natlan-charm-trail'
    quest = accept(kachina)
    collect(452)
    cross(charms)
    collect(331)
    fight(lambda: quest.count == 3, (570, 480))
    collect(1116)
    collect(1480, 386)
    cross(hub)
    collect(452)
    act('story_charm_color:teal')
    act('story_charm_pattern:row')
    act('story_charm_confirm')
    report(kachina)

    mualani, course, cove = 'natlan-mualani-surf', 'natlan-surf-run', 'natlan-surf-cove'
    quest = accept(mualani)
    collect(302)
    cross(course)
    collect(190)
    for _ in range(850):
        if not state.surfRound:
            break
        actor = trail.actor
        if actor.ground and (462 <= actor.x < 532 or 1015 <= actor.x < 1080):
            act('jump')
        tick(1, trail.inputs['right'])
    assert quest.count == 3
    cross(cove)
    collect(445)
    wait(lambda: frame().storySurf.ready, ticks=350)
    act('story_surf_hit')
    tick()
    assert quest.count == 4
    cross(hub)
    report(mualani)

    kinich, hunt = 'natlan-kinich-ambush', 'natlan-kinich-hunt'
    quest = accept(kinich)
    collect(392)
    cross(hunt)
    fight(lambda: quest.count == 2, (810, 480))
    assert quest.huntNotes.outcome == 'direct'
    cross(hub)
    report(kinich)

recovered_gear = None
if empty_start:
    before = equipment_snapshot()
    rewards = earn_ridge_watch_pair(lua, core, trail, 'ii')
    act('story_fast:' + hub)
    assert state.story.node == hub
    recovered_gear = dict(before=before, after=equipment_snapshot(), rank='ii', rewards=rewards)
    mark('ridge-watch-gear')

entry, ridge, slope_side, boulder = 'natlan-entry', 'nat-wp-72413', 'nat-wp-72414', 'nat-wp-72440'
wall_quest = 'natlan-ancient-excavation-wall'


def claim_wall_reward():
    before_wall = equipment_snapshot()
    act('story_fast:' + hub)
    assert state.story.node == hub
    accept(wall_quest)
    water, ledge = 'tepeacac-waterfall-wall', 'ancient-excavation-upper-ledge'
    cross(entry, ridge, slope_side, water)
    collect(382)
    cross(ledge)
    collect(1302, 272)
    act('story_fast:' + hub)
    assert state.story.node == hub
    report(wall_quest)
    act('weapon_equip:traveler:SW06')
    assert core.equippedWeapon(state, 'traveler') == 'SW06'
    return before_wall, equipment_snapshot()


def refresh_artifacts():
    equipment = {}
    if state.active != 1:
        tick(50)
        act('swap')
        tick(50)
    for role in (1, 2):
        assert state.active == role
        equipment[role] = []
        for slot in range(1, 6):
            choices = [item for item in state.inventory['items'].values() if item.slot == slot and item.owner == 0]
            if draft:
                choices += [item for item in state.inventory['items'].values() if item.slot == slot and item.owner == role]
                if not choices:
                    continue
            best = max(choices, key=lambda item: (item.rarity, item.itemLv, item.id))
            if best.owner != role:
                act('artifact_equip:' + str(best.id))
            assert best.owner == role
            equipment[role].append(best.id)
        act('swap')
        tick(50 if draft else 26)
    return equipment


equipment = ({role: [item.id for item in state.inventory['items'].values() if item.owner == role]
              for role in (1, 2)} if args.earned_start else refresh_artifacts())


def clear_backlog():
    items = state.inventory['items']
    if args.earned_start:
        while len(state.inventory.ground):
            for item in list(items.values()):
                if item.id not in carried_ids and item.owner == 0 and not item.locked:
                    act('artifact_sell:' + str(item.id))
            pending = len(state.inventory.ground)
            act('artifact_recover')
            assert len(state.inventory.ground) < pending
        return
    spare = sorted(
        (item for item in items.values() if item.owner == 0 and not item.locked),
        key=lambda item: (item.rarity, item.itemLv, item.id),
    )
    for item in spare[:max(0, len(items) - 55)]:
        act('artifact_sell:' + str(item.id))
    act('artifact_recover')
    assert len(state.inventory.ground) == 0


if not args.earned_start:
    replay_regional_sides(ROOT, 'natlan', lua, trail, 120, output_root=run_root)

clear_backlog()
quarry, rocky_road, port, ship = 'natlan-quarry-road', 'natlan-field', 'natlan-port', 'natlan-voyage'
destination, approach, nod = 'nod-port', 'nod-field', 'nod-town'
cross(quarry, rocky_road, port)
near(720)
closed = frame().storyNearbyPortal
assert closed.to == ship and not closed.available and closed.level == 120
act('story_nearby_portal')
assert state.story.node == port and not state.voyage

red_clay, rock_shelves, domain = 'natlan-terrace-red-clay', 'natlan-east-valley-rocks', 'sites-hunt-73159'
if args.earned_start:
    assert closed.levelExpRemaining == core.expRemainingToLevel(state, 120)
    record_level_guide(ship, 120, red_clay)
cross(rocky_road, quarry, hub, entry, ridge, slope_side, boulder)
for stage, required in ((red_clay, 110), (rock_shelves, 115), (domain, 119)):
    act('world_map_toggle')
    act('world_map_layer:hunt')
    act('world_map_select:' + stage)
    guide = frame().worldMap.guide
    if required == 110:
        assert guide.status == 'ready'
    else:
        assert guide.status == 'blocked' and guide.reason == f'必要Lv{required}', (stage, guide.reason)
    act('world_map_close')

recovery_trips, inventory_trips = 0, 0
hunting = []
gear_updates = {}
route_hunts = [(red_clay, boulder, 115), (rock_shelves, slope_side, 119), (domain, slope_side, 120)]
if draft:
    route_hunts.insert(0, (red_clay, boulder, 112))
for stage, parent, threshold in route_hunts:
    if state.progression.level >= threshold:
        continue
    if state.story.node != parent:
        cross(parent)
    enemy_level = nodes[stage]['level']
    exp_per_enemy = LEVELS[enemy_level - 1]['normal_enemy_base_exp']
    min_exp = exp_per_enemy
    if threshold-enemy_level >= 5:
        min_exp = int(exp_per_enemy * RUNTIME_EXP['gap']['player_higher_by_5_to_10'] + .5)
    totals = dict(stage=stage, sorties=0, kills=0, xp=0, ticks=0)
    if draft and threshold == 120:
        start_save = validate_save(native(core.checkpoint(state)))
        (work/'lv119-hunt-start.json').write_text(json.dumps(start_save, ensure_ascii=False), encoding='utf8')
    remaining_exp = core.expRemainingToLevel(state, threshold)
    max_passes = ceil(remaining_exp/min_exp) if args.earned_start else 125
    for _ in range(max_passes):
        if state.progression.level >= threshold:
            break
        needs_recovery = trail.actor.hp < 95 or (draft and (state.actors[1].hp < 95 or state.actors[2].hp <= 0))
        needs_inventory = len(state.inventory.ground) >= 12
        if needs_recovery or needs_inventory:
            act('story_fast:' + hub)
            assert state.story.node == hub and trail.actor.hp == trail.actor.maxhp
            if needs_inventory:
                clear_backlog()
                inventory_trips += 1
            if needs_recovery:
                recovery_trips += 1
            act('story_fast:' + parent)
            assert state.story.node == parent
        if args.hunt_audit and totals['sorties'] == 0:
            write_checkpoint(work, stage, parent, 370 if stage == domain else None, core, state)
        cross(stage)
        before_kills, before_xp, before_hits = state.kills, state.progression.killXp, state.hits
        if stage == domain:
            near(370)
        act('auto')
        elapsed = farm(core, state, threshold, trail.idle, draft)
        act('auto')
        kills, xp = state.kills - before_kills, state.progression.killXp - before_xp
        if draft and kills == 0:
            print(dict(stage=stage, elapsed=elapsed, hits=state.hits-before_hits, active=state.active,
                       stats=[dict(atk=a.atk, hp=a.hp, maxhp=a.maxhp, x=a.x, y=a.y) for a in state.actors.values()],
                       ground=len(state.inventory.ground), attackAllowed=core.canAttack(state),
                       sampleEnemies=[dict(x=e.x, y=e.y, hp=e.hp, maxhp=e.maxhp)
                                      for e in list(state.enemies.values())[:5]]), flush=True)
        assert kills > 0 and kills * min_exp <= xp <= kills * exp_per_enemy and state.returns == 0, (
            stage, kills, xp, elapsed, trail.actor.x, trail.actor.hp,
        )
        totals['sorties'] += 1
        totals['kills'] += kills
        totals['xp'] += xp
        totals['ticks'] += elapsed
        cross(parent)
    assert state.progression.level == threshold, (stage, threshold, state.progression.level)
    totals['seconds'] = round(totals.pop('ticks') / 60, 2)
    hunting.append(totals)
    mark('lv' + str(threshold))
    if args.earned_start:
        tier_save = validate_save(native(core.checkpoint(state)))
        (work / f'lv{threshold}.json').write_text(json.dumps(tier_save, ensure_ascii=False) + '\n', encoding='utf8')
        if threshold == 115:
            record_level_guide(domain, 119, rock_shelves)
        elif threshold == 119:
            record_level_guide(ship, 120, domain)
    if draft and threshold == 112:
        before_wall, after_wall = claim_wall_reward()
        if args.draft_gear == 'empty':
            clear_backlog()
            equipment = refresh_artifacts()
            gear_updates[112] = dict(before=after_wall, after=equipment_snapshot(), equipped=equipment)
        act('story_fast:' + boulder)
        assert state.story.node == boulder
    refresh_due = draft and (threshold == 119 or threshold == 115 and args.draft_gear == 'empty')
    if refresh_due:
        before = equipment_snapshot()
        act('story_fast:' + hub)
        assert state.story.node == hub and state.actors[1].hp == state.actors[1].maxhp
        clear_backlog()
        equipment = refresh_artifacts()
        gear_updates[threshold] = dict(before=before, after=equipment_snapshot(), equipped=equipment)
        act('story_fast:' + parent)
        assert state.story.node == parent

cross(ridge, entry, hub)
act('world_map_toggle')
act('world_map_region:region-07')
act('world_map_select:' + nod)
guide = frame().worldMap.guide
expected = [quarry, rocky_road, port, ship, destination, approach, nod]
assert guide.status == 'ready' and [stop.id for stop in guide.stops.values()] == expected
assert [stop.mode for stop in guide.stops.values()] == ['walk', 'walk', 'walk', 'boat', 'boat', 'walk', 'walk']
assert guide.stops[5].hint == '出航から90秒で着岸'
act('world_map_close')
cross(quarry, rocky_road, port)
ready = validate_save(native(core.checkpoint(state)))
ready_path = work / 'nod-ready-save.json'
ready_bytes = (json.dumps(ready, ensure_ascii=False) + '\n').encode('utf8')
ready_path.write_bytes(ready_bytes)
port_ready = dict(sha256=sha256(ready_bytes).hexdigest(), elapsedSeconds=round(state.t - started_at, 2),
                  kills=state.kills, totalExp=state.progression.total)
cross(ship)
voyage = state.voyage
assert voyage.destination == destination and voyage.total == 90
sea_save = validate_save(native(core.checkpoint(state)))
assert core.restore(lua.table_from(sea_save, recursive=True), 12).story.node == port
act('world_map_toggle')
at_sea = state.t
tick(60)
assert state.t == at_sea and state.story.node == ship
act('world_map_close')
tick(ceil((voyage.arrives - state.t) * 60) - 2)
assert state.story.node == ship
wait(lambda: state.story.node == destination, ticks=5)
seconds = round(state.t - voyage.started, 2)
assert seconds == 90 and not state.voyage
cross(approach, nod)
mark(nod)
assert state.returns == 0
saved = validate_save(native(core.checkpoint(state)))
restored = core.restore(lua.table_from(saved, recursive=True), 12)
assert restored.story.node == nod and restored.progression.total == state.progression.total
quests = chapter_quests
assert all(restored.story.quests[id].status == 'complete' and restored.story.quests[id].cycles == 1 for id in quests)
next_quest = 'nod-first-treasure'
core.action(restored, 'story_accept:' + next_quest)
assert restored.story.quests[next_quest].status == 'active'

stopover = core.restore(lua.table_from(ready, recursive=True), 12)
stopover_walk = TrailWalk(lua, core, stopover, edges, exits)
dock = 'ochkanatlan-dock'
stopover_walk.cross(ship)
stopover_walk.cross(dock)
assert stopover.story.node == dock and not stopover.voyage
stopover_walk.cross(ship)
assert abs(stopover.voyage.arrives - stopover.t - 40) < 1e-8
wait_clock = lua.eval('''function(C,s)
    for _=1,2401 do C.step(s,1/60,{}) end
end''')
wait_clock(core, stopover)
assert stopover.story.node == destination and not stopover.voyage

(work / 'nod-save.json').write_text(json.dumps(saved, ensure_ascii=False) + '\n', encoding='utf8')
result = dict(sourceSha256=sha256(source).hexdigest(), route=milestones, completedQuests=quests, hunts=hunting, equippedEarnedArtifactIds=equipment,
              recoveryTrips=recovery_trips, inventoryTrips=inventory_trips,
              partyWipes=state.returns, ferrySeconds=seconds, stopoverResumeSeconds=40,
              seaSaveRestoredToPort=True, mapPausesVoyage=True, savedAndRestored=True,
              firstNodQuestAvailable=next_quest,
              scope='Continuation of the new Lv1 adventure. Scripted Lua inputs and auto-battle for hunting.')
if draft:
    result.update(draftGear=args.draft_gear, gearOnArrival=arrival_equipment,
                  beforeWall=before_wall, afterWall=after_wall, gearOnDeparture=equipment_snapshot(),
                  artifactRecovery=recovered_gear, gearUpdates=gear_updates)
    assert restored.story.quests[wall_quest].status == 'complete'
    assert core.equippedWeapon(restored, 'traveler') == 'SW06'
if args.after_revisits or args.earned_start:
    for key, record in checkpoint['story']['quests'].items():
        if record['status']=='complete':
            assert saved['story']['quests'][key]==record
if args.after_revisits:
    result['sourceSha256'] = sha256(source.replace(b'\r\n',b'\n')).hexdigest()
    (run_root/'evidence/natlan-after-fontaine-save.json').write_bytes((json.dumps(saved,ensure_ascii=False,sort_keys=True)+'\n').encode('utf8'))
if args.earned_start:
    saved_ids = {item['id'] for item in saved['inventory']['items']} | {
        drop['item']['id'] for drop in saved['inventory']['ground']}
    assert carried_ids <= saved_ids
    result.update(startLevel=111, portReady=port_ready, preservedPriorQuests=len(checkpoint['story']['quests']),
                  carriedArtifacts=len(carried_ids), levelGuides=level_guides)
    result_path = run_root / 'evidence/earned-natlan-port-lua.json'
else:
    result_path = (work if args.hunt_audit else run_root/'evidence') / f'natlan-fresh-route{suffix}.json'
if args.hunt_pace_trial:
    result['huntPaceTrial'] = args.hunt_pace_trial
result_path.write_text(json.dumps(result, indent=2) + '\n', encoding='utf8')
