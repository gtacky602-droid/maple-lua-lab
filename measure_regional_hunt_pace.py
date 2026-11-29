"""Compare matched Lua hunt runs on six fields from the earned regional route."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from runtime import ROOT, native, runtime
from savegame import validate_save
from test_earned_hunts import CHASE
from tools.waypoint_test import TrailWalk


REGIONS = (('natlan', 100), ('nod', 120))
MODES = ('normal', 'auto', 'auto_reentry')
CAMPAIGN_SORTIE_SECONDS = 75
SAMPLE_WINDOW = 12


def read(path):
    return json.loads(path.read_bytes())


def measure(lua, core, graph, fixture, mode, duration, begin_kill_count, end_kill_count, daily=None):
    """Retain the earned gear and play through the same entrance for every mode."""
    advance = lua.eval('function(C,s,n,input) for _=1,n do C.step(s,1/60,input) end end')
    chase = lua.eval(CHASE)
    save = validate_save(fixture['save'])
    state = core.restore(lua.table_from(save, recursive=True), 12)
    node, parent, start_x = (fixture[key] for key in ('stage', 'parent', 'startX'))
    hub = graph[node]['checkpoint']
    exits = {id:row['exits'] for id,row in graph.items()}
    edges = {(id,gate['to']):gate for id,gates in exits.items() for gate in gates}
    trail = TrailWalk(lua, core, state, edges, exits)

    def action(key):
        core.action(state, key)

    def set_auto(value):
        if bool(state.auto) != value:
            action('auto')

    def warp(destination):
        if state.story.node != destination:
            action('story_fast:'+destination)
        assert state.story.node == destination, (state.story.node, destination, state.storyNotice)

    def enter():
        if fixture.get('entryRoute') and state.story.node != parent:
            warp(hub)
            for stage in fixture['entryRoute']:
                trail.cross(stage)
        else:
            warp(parent)
            trail.cross(node)
        assert state.story.node == node
        if start_x is not None:
            trail.approach(start_x, 480, 'hunt starting point')

    def recover():
        warp(hub)
        items = list(state.inventory['items'].values())
        spare = sorted(
            (item for item in items if item.owner == 0 and not item.locked),
            key=lambda item: (item.rarity, item.itemLv, item.id),
        )
        for item in spare[:max(0,len(items)-55)]:
            action('artifact_sell:'+str(item.id))
        action('artifact_recover')
        assert not len(state.inventory.ground) and core.canAttack(state), state.storyNotice
        enter()

    def tick(count):
        if mode == 'normal':
            actor = trail.actor
            candidates = (e for e in state.enemies.values() if e.hp>0 and e.spawnId and not e.noRewards and not e.boss)
            target = min(candidates,key=lambda e:abs(e.x-actor.x)+2*abs(e.y-actor.y),default=None)
            if target is not None:
                chase(core, state, target, count)
                return
        advance(core,state,count,trail.idle)

    if daily:
        warp(hub)
        assert hub == daily['hub']
        core.dailyBind(state, '0123456789abcdef0123456789abcdef', 2)
        action('daily_accept:'+daily['id'])
        assert state.daily.ledger.activeSlots[1].id == daily['id']
    enter()
    start = state.t
    enemy_hp = [enemy.maxhp for enemy in state.enemies.values()]
    proof = {
        'sourceNode': save['story']['node'], 'parent': parent, 'level': state.progression.level,
        'startExp': state.progression.total, 'actors': [
            {key:a[key] for key in ('id', 'atk', 'hp', 'maxhp', 'x', 'y')}
            for a in state.actors.values()
        ],
        'equippedArtifacts': [item['id'] for item in save['inventory']['items'] if item['owner']],
        'weapon': core.equippedWeapon(state,'traveler'), 'companion': state.companion,
        'activeActor': state.active, 'placed': len(state.enemies),
        'enemyHpRange': [min(enemy_hp),max(enemy_hp)],
        'inventoryItems': len(state.inventory['items']), 'pendingLoot': len(state.inventory.ground),
    }
    assert proof['level'] >= graph[node]['level']
    defeats = state.returns
    runs = []
    actor_kills = [0,0,0]
    defeated_spawns = set()
    min_x = max_x = trail.actor.x
    limit = start + duration
    while state.t < limit - 1e-8:
        set_auto(mode != 'normal')
        bout_began, before_kills, before_exp = state.t, state.kills, state.progression.killXp
        bout_end = min(limit, bout_began + CAMPAIGN_SORTIE_SECONDS) if mode=='auto_reentry' else limit
        begin_kill_count(state)
        while state.t < bout_end - 1e-8:
            if state.story.node != node or trail.actor.hp < 65 or len(state.inventory.ground) >= 12:
                break
            step_count = min(SAMPLE_WINDOW,round((bout_end-state.t)*60))
            tick(step_count)
            if state.story.node == node:
                min_x = min(min_x,trail.actor.x)
                max_x = max(max_x,trail.actor.x)
        observed = end_kill_count()
        for i, count in enumerate(observed.actors.values()):
            actor_kills[i] += count
        defeated_spawns.update(observed.spawns.keys())
        set_auto(False)
        done = state.t >= limit - 1e-8
        low_hp = state.story.node != node or trail.actor.hp < 65
        full = len(state.inventory.ground) >= 12
        row = dict(seconds=round(state.t-bout_began,2), kills=state.kills-before_kills,
                   killExp=state.progression.killXp-before_exp, lowHp=low_hp, pendingLoot=len(state.inventory.ground))
        if done:
            row['next'] = 'finish'
        elif low_hp or full:
            row['next'] = 'recovery' if low_hp else 'inventory'
            recover()
        else:
            assert mode == 'auto_reentry'
            row['next'] = 'reentry'
            trail.cross(parent)
            enter()
        runs.append(row)
        assert len(runs) < 80, 'Repeated zero-length outings'

    # No bout runs past the sample window. An inventory trip can finish after it.
    # Its out-of-window tail never contributes to the rate denominator.
    elapsed = min(state.t, limit)-start
    last_trip_tail = round(max(0, state.t-limit), 2)
    kills = sum(row['kills'] for row in runs)
    assert state.returns>=defeats
    assert sum(actor_kills) == kills, (node,mode,actor_kills,kills)
    result = dict(
        elapsedSeconds=round(elapsed,2), combatSeconds=round(sum(row['seconds'] for row in runs),2),
        kills=kills, killsPerMinute=round(kills*60/elapsed,2), killExp=sum(row['killExp'] for row in runs),
        finalLevel=state.progression.level, wipes=state.returns-defeats,
        inventoryReturns=sum(row['next']=='inventory' for row in runs),
        recoveryReturns=sum(row['next']=='recovery' for row in runs),
        reentries=sum(row['next']=='reentry' for row in runs),
        killsByActor=dict(traveler=actor_kills[0], companion=actor_kills[1], other=actor_kills[2]),
        distinctDefeatedSpawns=len(defeated_spawns), playerXRange=[round(min_x,1),round(max_x,1)],
        runs=runs,
    )
    if last_trip_tail:
        result['secondsFinishingTripAfterWindow'] = last_trip_tail
    if daily:
        status = state.daily.ledger.activeSlots[1]
        count = status.count
        assert 0 <= count <= daily['goal']
        warp(hub)
        xp = state.progression.questXp
        for _ in range(2):
            action('daily_claim:'+daily['id'])
            core.dailySettle(state)
        reward = state.progression.questXp-xp
        assert reward == (daily['xp'] if count==daily['goal'] else 0)
        restored = core.restore(lua.table_from(validate_save(native(core.checkpoint(state))),recursive=True),12)
        assert restored.daily.ledger.activeSlots[1].count == count
        assert restored.daily.ledger.activeSlots[1].claimed == status.claimed
        assert restored.progression.questXp == state.progression.questXp
        result['daily'] = dict(id=daily['id'],count=count,goal=daily['goal'],claimed=bool(status.claimed),
                               rewardExp=reward,restored=True)
    return proof, result


def kill_counter(lua, core):
    return lua.execute("""
        return function(C)
            local tracked, counts
            local credit = C.creditDefeat
            C.creditDefeat = function(s,e,owner)
                if s == tracked then
                    local actor = (owner==1 or owner==2) and owner or 3
                    counts.actors[actor] = counts.actors[actor] + 1
                    if e.spawnId then counts.spawns[e.spawnId] = true end
                end
                return credit(s,e,owner)
            end
            return function(s)
                tracked = s
                counts = {actors={0,0,0}, spawns={}}
            end, function()
                tracked = nil
                return counts
            end
        end
    """)(core)


def main(directory, output, duration, draft_hp, trial):
    lua, core = runtime(hunt_pace_trial=trial if trial!='standard' else None)
    if draft_hp:
        apply_hp = lua.execute((ROOT/'field-balance.lua').read_text(encoding='utf8'))
        apply_hp(core, lua.table_from(read(ROOT/'content/field-balance-draft.json'), recursive=True))
    begin_kill_count, end_kill_count = kill_counter(lua, core)
    graph_path = ROOT/'content/story-graph.json'
    graph = {node['id']:node for node in read(graph_path)['nodes']}
    trial_fields = read(ROOT/'content/hunt-pace-trial.json')['fields'] if trial else None
    regional_daily = {'natlan':'daily-nat-training','nod':'daily-nod-night-patrol'}
    quests = {q['id']:q for q in read(ROOT/'content/daily-quests.json')['quests']}
    campaign = read(ROOT/'evidence/standard-campaign-checkpoints.json')
    graph_digest = sha256(graph_path.read_bytes()).hexdigest()
    assert campaign['worldGraphSha256'] == graph_digest
    checkpoints = {item['level']:item['saveSha256'] for item in campaign['checkpoints']}
    results = []
    for region, level in REGIONS:
        reference = read(ROOT/'evidence'/f'{region}-fresh-route.json')
        route = read(directory/region/f'{region}-fresh-route.json')
        assert route['sourceSha256'] == reference['sourceSha256'] == checkpoints[level]
        assert route['hunts'] == reference['hunts'], region
        for past in route['hunts']:
            stage = past['stage']
            if trial_fields and stage not in trial_fields:
                continue
            filename = directory/region/f'{stage}-entry.json'
            raw = filename.read_bytes()
            fixture = json.loads(raw)
            assert fixture['stage'] == stage
            variants, start = {}, None
            for mode in MODES:
                entry, variants[mode] = measure(
                    lua, core, graph, fixture, mode, duration, begin_kill_count, end_kill_count,
                    quests[regional_daily[region]] if trial else None,
                )
                if not draft_hp:
                    assert variants[mode]['kills']>0,(stage,mode)
                if start is not None:
                    assert start == entry, (stage,mode)
                start = entry
            results.append(dict(region=region,node=stage,name=graph[stage]['name'],checkpointSha256=sha256(raw).hexdigest(),
                                start=start,campaign=past | {'killsPerMinute': round(past['kills']*60/past['seconds'],2)},
                                samples=variants))
            print(stage, {mode:row['killsPerMinute'] for mode,row in variants.items()}, flush=True)
    report = dict(
        worldGraphSha256=graph_digest, targetSecondsPerRun=duration, campaignSortieSeconds=CAMPAIGN_SORTIE_SECONDS,
        ordinaryHp='field-balance-draft.json (ordinary HP only)' if draft_hp else 'standard',
        sourceSaveSha256={region:checkpoints[level] for region,level in REGIONS},
        scope='Lua comparison using identical earned checkpoints per field. Scripted normal attack, run and jump '
              'inputs, with the companion AI active, versus either sustained auto or timed gate re-entry. '
              'Post-entry elapsed time includes recovery, returns and re-entry. No human playtime measured.',
        fields=results,
    )
    if trial:
        report['huntTrial'] = trial
        report['trialFields'] = trial_fields
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf8')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--checkpoints', type=Path, default=ROOT/'work/regional-hunt-pace')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--draft-hp', action='store_true', help='Apply only the ordinary enemy HP preset')
    parser.add_argument('--hunt-trial',choices=('standard', 'respawn', 'patrol', 'combined'),help='Measure the three pace trial fields and their daily contracts')
    parser.add_argument('--seconds', type=int, default=300)
    args = parser.parse_args()
    if args.seconds <= 0:
        parser.error('--seconds must be positive')
    if args.draft_hp and args.hunt_trial:
        parser.error('Measure HP and hunt pace separately')
    filename = ('regional-hunt-pace-draft-hp-lua.json' if args.draft_hp else
                f'hunt-pace-trial-{args.hunt_trial}-lua.json' if args.hunt_trial else 'regional-hunt-pace-lua.json')
    main(args.checkpoints, args.output or ROOT/'evidence'/filename, args.seconds, args.draft_hp,args.hunt_trial)
