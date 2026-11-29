"""Clear every ranked weekly tier using the portals and the carried adventure save."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from experience import resolve_weekly_rewards
from runtime import ROOT, native, runtime
from test_earned_branch_quests import Journey, graph

def write(path, value):
    path.write_bytes((json.dumps(value, ensure_ascii=False, sort_keys=True)+'\n').encode())

parser = ArgumentParser(description=__doc__)
parser.add_argument('--from-save', type=Path)
parser.add_argument('--output-dir', type=Path)
parser.add_argument('--inventory-baseline', type=Path, help='Preserve this earlier bag while recycling loot earned during the weekly tour')
args = parser.parse_args()
if bool(args.from_save) != bool(args.output_dir):
    parser.error('--from-save and --output-dir must be provided together')
if args.inventory_baseline and not args.from_save:
    parser.error('--inventory-baseline requires an explicit campaign save')
source = args.from_save.resolve() if args.from_save else ROOT/'evidence/stygian-tier-expedition-save.json'
directory = args.output_dir or ROOT/'evidence'
directory.mkdir(parents=True, exist_ok=True)
trip=Journey(source,runtime(),select_traveler=True)
seed=trip.snapshot()
protected_items={item['id'] for item in seed['inventory']['items']}
baseline_sha=None
if args.inventory_baseline:
    baseline_raw=args.inventory_baseline.read_bytes()
    baseline=json.loads(baseline_raw)
    baseline_items={item['id'] for item in baseline['inventory']['items']}
    assert baseline_items<=protected_items
    assert baseline['weapons']==seed['weapons'] and baseline['companion']==seed['companion']
    protected_items=baseline_items
    baseline_sha=sha256(baseline_raw).hexdigest()
fight=trip.lua.execute((ROOT/'tools/earned_boss_driver.lua').read_text('utf8'))
weekly=resolve_weekly_rewards(json.loads((ROOT/'content/weekly-boss-spawns.json').read_bytes())['weeklyBosses'])
wins=[]
repeats=[]
for spec in weekly:
    if spec.get('original'):
        continue
    node,key=spec['node'],spec['id']
    origin,gate=next((n['id'],g) for n in graph['nodes'] for g in n['exits'] if g['to']==node)
    hub=next((q['hub'] for q in graph['quests'] if q.get('target')==spec['storyChallenge']),'mond-town')
    tiers=list(enumerate(spec['modes'],1))
    for index,rules in [*tiers,tiers[-1]]:
        if rules['id']=='entry':
            continue
        trip.warp(hub)
        bag=trip.state.inventory
        trip.act('artifact_recover')
        while True:
            spares=[item for item in bag['items'].values()
                    if item.id not in protected_items and not item.locked and item.owner==0]
            if not spares:
                break
            count=len(bag['items'])
            for item in spares:
                trip.act('artifact_sell:'+str(item.id))
            assert len(bag['items'])<count,'Weekly loot could not be sold at the commission hub'
            if not len(bag.ground):
                break
            trip.act('artifact_recover')
        assert trip.core.canAttack(trip.state),f'{key}: {len(bag.ground)} pending artifacts would block the route'
        trip.travel(origin)
        trip.approach(gate['x'],gate.get('y',480),node)
        desk=trip.frame().weeklyDesk
        if desk.remaining>0:
            trip.tick(round(desk.remaining*60)+1)
            desk=trip.frame().weeklyDesk
        mode=desk.modes[index]
        assert mode.available and mode.id==rules['id']
        record_key=key+':'+mode.id
        checkpoint=trip.snapshot()
        before=checkpoint['endgame']['weekly']
        prior=before.get(record_key,{}).get('clears',0)
        assert prior==0 or (prior==1 and index==len(tiers))
        trip.act('weekly_start:'+record_key)
        s=trip.state
        slot=s.weeklySlots[key]
        assert s.story.node==node and slot.mode.id==mode.id
        xp,mora=s.progression.total,s.mora
        result=native(fight(trip.core,s,slot,'weekly',60*300,'mechanics'))
        if result['status']!='clear' and args.output_dir:
            write(directory/'weekly-failed-checkpoint.json',checkpoint)
            write(directory/'weekly-failed-result.json',dict(
                record=record_key,node=s.story.node,result=result,
                actors=[dict(x=a.x,y=a.y,hp=a.hp,maxHp=a.maxhp) for a in s.actors.values()]))
        assert result['status']=='clear',(record_key,result['status'],result['hpRemaining'])
        delta=[s.progression.total-xp,s.mora-mora]
        expected=[mode.xp,mode.mora] if prior else [mode.xp+mode.firstXp,mode.mora+mode.firstMora]
        assert delta==expected,(record_key,delta,expected)
        trip.restore()
        after=trip.snapshot()
        records=after['endgame']['weekly']
        assert records[record_key]['clears']==prior+1
        assert {k:v for k,v in records.items() if k!=record_key}=={k:v for k,v in before.items() if k!=record_key}
        rows=repeats if prior else wins
        rows.append(dict(id=key,node=node,mode=mode.id,ticks=result['ticks'],xp=delta[0],mora=delta[1]))
        print(spec['controller'],mode.id,result['ticks'],flush=True)
assert set(records)=={s['id']+':'+m['id'] for s in weekly for m in s.get('modes',[])}
assert after['story']['quests']==seed['story']['quests']
assert after['story']['visited']==seed['story']['visited']
assert after['endgame']['stygian']==seed['endgame']['stygian']
assert protected_items<={i['id'] for i in after['inventory']['items']}
write(directory/'weekly-tier-expedition.json',dict(source=source.name,sourceSha256=trip.source,
      protectedInventorySha256=baseline_sha or trip.source,protectedItems=len(protected_items),wins=wins,repeats=repeats))
write(directory/'weekly-tier-expedition-save.json',after)
