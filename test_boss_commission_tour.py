"""Accept, replay and report the outstanding boss commissions on the atlas save."""
from argparse import ArgumentParser
import json
from pathlib import Path

from runtime import ROOT,runtime
from story_scope import suspended_stage_returns
from test_earned_branch_quests import graph,quests
from test_earned_survey_itineraries import SurveyJourney

def read(path):
    return json.loads((ROOT/path).read_bytes())

def write(path,data):
    (ROOT/path).write_bytes((json.dumps(data,ensure_ascii=False,sort_keys=True)+'\n').encode())

parser = ArgumentParser(description=__doc__)
parser.add_argument('--from-save', type=Path)
parser.add_argument('--output-dir', type=Path)
scope = parser.add_mutually_exclusive_group()
scope.add_argument('--stygian-only', action='store_true', help='Run the seven Stygian commissions on an earned save')
scope.add_argument('--weekly-only', action='store_true', help='Run the ranked and original weekly commissions')
args = parser.parse_args()
if bool(args.from_save) != bool(args.output_dir):
    parser.error('--from-save and --output-dir must be provided together')
if (args.stygian_only or args.weekly_only) and not args.from_save:
    parser.error('A limited tour requires an earned input save and separate output directory')
source = args.from_save.resolve() if args.from_save else ROOT / 'evidence/northern-gates-save.json'
if args.output_dir:
    args.output_dir.mkdir(parents=True, exist_ok=True)
engine=runtime()
trip=SurveyJourney(source,engine,select_traveler=True)
fight=trip.lua.execute((ROOT/'tools/earned_boss_driver.lua').read_text('utf8'))
field={b['storyChallenge']:b for b in read('content/field-boss-spawns.json')['fieldBosses'] if b.get('storyChallenge')}
weekly={b['storyChallenge']:b for b in read('content/weekly-boss-spawns.json')['weeklyBosses']}
matches=read('content/stygian-matches.json')['matches']
start=trip.snapshot()
suspended = suspended_stage_returns(graph)
cases=[q for q in quests.values() if q['kind']=='boss' and q['hub'] not in suspended and q['target'] not in suspended
       and not q.get('legacyOnly') and start['story']['quests'].get(q['id'],{}).get('status')!='complete']
if args.stygian_only:
    targets = {'stygian-'+match for match in matches}
    cases = [q for q in cases if q['target'] in targets]
elif args.weekly_only:
    cases = [q for q in cases if q['target'] in weekly]
rows=[]
for q in cases:
    hub,key,target=q['hub'],q['id'],q['target']
    if trip.state.story.visited[hub]:
        trip.warp(hub)
    else:
        trip.travel(hub)
    trip.act('story_accept:'+key)
    s=trip.state
    assert s.story.quests[key], (key, s.storyNotice)
    bag=s.inventory
    if len(bag.ground)>=8:
        items=list(bag['items'].values())
        spare=sorted((a for a in items if not a.locked and a.owner==0),key=lambda a:(a.rarity,a.itemLv,a.id))
        for a in spare[:max(0,len(items)+len(bag.ground)+2-80)]:
            trip.act('artifact_sell:'+str(a.id))
        trip.act('artifact_recover')
    route_start = len(trip.itineraries)
    first_clear = None
    mode = None
    if target in field:
        kind='field'
        b=field[target]
        trip.travel(b['node'])
        slot=s.fieldSlots[b['id']]
        started, moves = s.t, set()
        for tick in range(18000):
            if s.story.quests[key].count>=q['goal']:break
            enemy=slot.enemy
            if not enemy or enemy.hp<=0:
                trip.tick(30)
                continue
            dx=enemy.x-trip.actor.x
            move=abs(dx)>55 or dx*trip.actor.dir<0
            if tick%45==0:trip.act('skill1')
            if tick%90==0:trip.act('skill2')
            trip.tick(1,trip.lua.table(left=move and dx<0,right=move and dx>0,jump=enemy.y<trip.actor.y-50,attack=True))
            if slot.cast:
                moves.add(slot.cast.move.id)
            assert s.story.node==b['node']
        battle = dict(seconds=round(s.t-started, 2), moves=sorted(moves))
    else:
        if target in weekly:
            kind='weekly'
            b=weekly[target]
            if b.get('original'):
                trip.travel(b['node'])
                mode = None
            else:
                origin,gate=next((n['id'],g) for n in graph['nodes'] for g in n['exits'] if g['to']==b['node'])
                trip.travel(origin)
                trip.approach(gate['x'],gate.get('y',480),b['node'])
                mode=trip.frame().weeklyDesk.modes[1]
                record_key=f"{b['id']}:{mode.id}"
                before=trip.snapshot()
                prior_clears=before['endgame'].get('weekly', {}).get(record_key, {}).get('clears', 0)
                xp, mora = s.progression.total, s.mora
                trip.act('weekly_start:'+b['id']+':'+mode.id)
            encounter=s.weeklySlots[b['id']]
        else:
            kind='stygian'
            match=target.removeprefix('stygian-')
            b=matches[match]
            trip.travel(b['hub'])
            trip.cross(b['node'])
            mode=trip.frame().stygianDesk.modes[1]
            record_key=f'{match}:{mode.id}'
            prior_clears=mode.record.clears if mode.record else 0
            xp, mora = s.progression.total, s.mora
            reward_id = s.inventory.nextId
            trip.act('stygian_start:'+match+':'+mode.id+':troupe')
            encounter=s.endgameRun
        assert (mode is None or mode.available) and encounter,key
        outcome=fight(trip.core,s,encounter,kind,60*240,'mechanics')
        assert outcome.status=='clear',(key,outcome.status)
        battle = dict(seconds=round(outcome.elapsed, 2), moves=[move.id for move in outcome.moves.values()])
    assert s.story.quests[key].count==q['goal'],(key,s.story.quests[key].count)
    if kind=='weekly' and mode is not None:
        frame = trip.frame()
        reward = frame.weeklyBoss.reward
        assert bool(reward.first) == (prior_clears == 0)
        assert (reward.xp, reward.mora) == (mode.xp + (mode.firstXp if reward.first else 0),
                                            mode.mora + (mode.firstMora if reward.first else 0))
        assert (s.progression.total - xp, s.mora - mora) == (reward.xp, reward.mora)
        assert trip.snapshot()['endgame']['weekly'][record_key]['clears'] == prior_clears + 1
        first_clear = dict(record=record_key, first=bool(reward.first), clears=prior_clears + 1,
                           xp=reward.xp, mora=reward.mora)
    if kind=='stygian':
        reward = trip.frame().endgameRun.matchReward
        assert bool(reward.first) == (prior_clears == 0)
        assert (reward.xp, reward.mora) == (mode.xp + (mode.firstXp if reward.first else 0),
                                            mode.mora + (mode.firstMora if reward.first else 0))
        assert (s.progression.total - xp, s.mora - mora) == (reward.xp, reward.mora)
        trip.restore()
        saved = trip.snapshot()
        assert saved['endgame']['stygian'][record_key]['clears'] == prior_clears + 1
        rewards = saved['inventory']['items'] + [
            drop['item'] for drop in saved['inventory'].get('ground', []) if drop['zone'] == 'town']
        awarded = [item for item in rewards if item['id'] >= reward_id]
        # Fixed count per difficulty plus the first-clear pick (BOSS_ARTIFACT_DROPS_V01).
        assert len(awarded) == len(reward.artifacts) == mode.artifacts.count + (1 if reward.first else 0)
        assert all(item['setId'] == 'troupe' for item in awarded)
        assert max(item['rarity'] for item in awarded) == reward.rank
        first_clear = dict(record=record_key, first=bool(reward.first), clears=prior_clears + 1,
                           xp=reward.xp, mora=reward.mora, rewardInBag=bool(reward.bag), artifactId=reward_id)
    trip.warp(hub)
    trip.report(key)
    trip.restore()
    assert trip.state.story.quests[key].status=='complete'
    rows.append(dict(**trip.reports[-1],kind=kind,node=b['node'],name=q['name'],hub=hub,
                     battle=battle, approaches=trip.itineraries[route_start:]))
    if first_clear is not None:
        rows[-1]['clearReward'] = first_clear
    if args.output_dir:
        write(args.output_dir.resolve() / 'commission-save.json', trip.snapshot())
        write(args.output_dir.resolve() / 'commission-proof.json', dict(seed=source.name, sourceSha256=trip.source, reports=rows))
    print('report',len(rows),key,flush=True)
save=trip.snapshot()
assert all(save['story']['quests'][r['quest']]['status']=='complete' for r in rows)
assert {q['id'] for q in cases}=={r['quest'] for r in rows}
assert all(save['story']['visited'].get(n) for n in start['story']['visited'])
assert all(save['story']['quests'][key] == record for key, record in start['story']['quests'].items()
           if record['status'] == 'complete')
if not args.output_dir:
    write('evidence/boss-commission-tour-save.json',save)
    write('evidence/boss-commission-tour-route.json',dict(seed=source.relative_to(ROOT).as_posix(),reports=rows))
if args.stygian_only:
    pending_ids = {drop['item']['id'] for drop in save['inventory']['ground']}
    reward_ids = {r['clearReward']['artifactId'] for r in rows}
    pending_rewards = pending_ids & reward_ids
    if pending_rewards:
        trip.act('artifact_recover')
        before = trip.snapshot()
        items = before['inventory']['items']
        remaining = {drop['item']['id'] for drop in before['inventory']['ground']}
        assert pending_rewards <= remaining
        spares = sorted((item for item in items
                         if item['owner'] == 0 and not item.get('locked') and item['id'] not in reward_ids),
                       key=lambda item:(item['rarity'],item['itemLv'],item['id']))
        assert len(spares) >= len(remaining) and len(items) == 80
        for item in spares[:len(remaining)]:
            trip.act('artifact_sell:'+str(item['id']))
        trip.act('artifact_recover')
    trip.restore()
    recovered = trip.snapshot()
    assert reward_ids <= {item['id'] for item in recovered['inventory']['items']}
    assert recovered['story']['quests'] == save['story']['quests']
    assert recovered['endgame']['stygian'] == save['endgame']['stygian']
    write(args.output_dir.resolve() / 'commission-recovery.json',
          dict(sourceSha256=trip.source, pendingFromWins=sorted(pending_rewards),
               recoveredFromWins=sorted(pending_rewards), reportsAndClearsRestored=True))
