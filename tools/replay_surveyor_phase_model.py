"""Replay Sol's published fight loop with the Surveyor phases and telegraphs from game Lua."""
import argparse
import gzip
import hashlib
import inspect
import json
import sys
from copy import deepcopy
from pathlib import Path
from statistics import median

MODEL_SHA = 'e8fbc2291b34e26c86378f364cdc8a200c2c4c48c0c8c7ef73470352a80b814f'

READ_CAST = """
return function(C, exp, stage, card)
 local s=C.new(12)
 C.action(s,'story_start'); C.grantExp(s,exp,'quest'); C.enterStoryNode(s,'liyue-harbor')
 C.action(s,'story_accept:surveyor-inspection'); C.enterStoryNode(s,'tide-calibration-hall')
 local w,spec=C.currentWeeklyBoss(s)
 w.intro,w.stage,w.transition=0,stage,0
 for i,id in ipairs(spec.rotations[stage]) do if id==card then w.sequence=i;break end end
 local a=s.actors[1]; a.x=480; s.actors[2].hp=0
 C.step(s,1/60,{})
 local cast=w.cast; assert(cast.move.id==card)
 local out={}
 for i,z in ipairs(cast.zones) do
  out[i]={tick=z.at,stop=z.untilTick,damage=cast.move.damage}
 end
 while w.cast==cast do
  local view=C.frame(s,'sprite','h48c32').weeklyBoss
  for i,z in ipairs(cast.zones) do
   if not out[i].first and cast.tick>=z.at-cast.move.warning and cast.tick<z.at then
    for _,v in ipairs(view.zones or {}) do
     if not v.active and v.left==z.left and v.right==z.right and v.top==z.top and v.bottom==z.bottom then
      out[i].first=cast.tick;break
     end
    end
   end
  end
  C.step(s,1/60,{})
 end
 for _,v in ipairs(out) do assert(v.first and v.first<v.tick) end
 return out
end
"""


def calibrated_loop(sol):
    original=inspect.getsource(sol.fight)
    edits={
        '    hp = enemy[\'hp\']': """    hp = enemy['hp']
    phase = 0
    reaction_state = (seed ^ 0x41c64e6d) & 0xffffffff""",
        """            move = moves[order[cursor[0] % len(order)]]""": """            if phase < len(enemy.get('phaseThresholds', [])) and hp <= enemy['hp']*enemy['phaseThresholds'][phase]:
                phase += 1
                order = enemy['phaseOrders'][phase]
                cursor[0] = 0
                window[:] = [0,0,0,0]
                push(now + enemy['transition'], 'move')
                continue
            reaction_state = (1664525*reaction_state+1013904223) & 0xffffffff
            scheduled_reaction = ((15,18,21,24)[reaction_state >> 30]+enemy.get('inputLag',0))/60
            move = moves[order[cursor[0] % len(order)]]""",
        "                push(now + impact['at'], 'imp', (move['id'], impact))": """                event_impact = dict(impact, reaction=scheduled_reaction) if enemy.get('screenClock') else impact
                push(now + impact['at'], 'imp', (move['id'], event_impact))""",
        """                reaction = tier['reaction'] * (math.exp(gauss(0, tier['reaction_sigma'])) if tier['reaction_sigma'] else 1)""": """                if 'reaction' in impact:
                    reaction = impact['reaction']
                else:
                    reaction = tier['reaction'] * (math.exp(gauss(0, tier['reaction_sigma'])) if tier['reaction_sigma'] else 1)""",
        "    return {'win': won": "    return {**({'bossDamage': enemy['hp']-hp} if enemy.get('measureDamage') else {}), 'win': won",
        "                tell = impact['at']": "                tell = impact.get('tell',impact['at'])",
    }
    # Optional observed contact rates are indexed by phase, move and impact.
    # With no rates supplied the original random stream and actor rules apply.
    edits.update({
        "    uptime = enemy.get('uptime', 1)": """    uptime = enemy.get('phaseUptime', {}).get('0', enemy.get('uptime', 1))
    contact_rates = enemy.get('contactRates', {})""",
        "            cursor[0] += 1": """            uptime = enemy.get('phaseUptime', {}).get(str(phase), uptime)
            cursor[0] += 1""",
        "            if not (tier['lapse'] and rnd() < tier['lapse']):": """            bucket = contact_rates.get(f"{phase}/{move_id}/{impact.get('slot',0)}")
            if bucket is not None:
                avoided = rnd() >= bucket['hits']/bucket['opportunities']
            elif not (tier['lapse'] and rnd() < tier['lapse']):""",
        "            hits_taken += 1": """            if bucket and bucket['damage']:
                amounts = sorted(bucket['damage'].items(), key=lambda entry: int(entry[0]))
                taken = int(rng.choices([a for a,_ in amounts], [w for _,w in amounts])[0])
            hits_taken += 1""",
        "            if len(actors) > 1 and active == 0 and move_id != 'contact':": """            if not enemy.get('controlledContactOnly') and len(actors) > 1 and active == 0 and move_id != 'contact':""",
    })
    for old,new in edits.items():
        assert original.count(old)==1, old
        original=original.replace(old,new)
    namespace=dict(vars(sol))
    exec(original,namespace)
    return namespace['fight']


def score(rows):
    wins=[r['time'] for r in rows if r['win']]
    return {'n':len(rows),'wins':len(wins),'rate':len(wins)/len(rows),
            'medianWinSeconds':median(wins) if wins else None,'winsAbove480':sum(t>480 for t in wins)}


def with_lua_windows(base, spec, actual):
    full=deepcopy(base)
    full.update(phaseOrders=spec['rotations'],phaseThresholds=spec['thresholds'],
                transition=(1+spec['transitionTicks'])/60,rotation=spec['rotations'][0])
    for move in full['moves']:
        template=move['impacts'][0]
        # TS09's separated left/right stripes arrive simultaneously. One actor
        # can touch at most one stripe. A shared time window gets one risk draw.
        slots = {(z['tick'], z['stop'], z['first'], z['damage']) for z in actual[move['id']]}
        move['impacts']=[dict(template,at=t/60,active=(end-t)/60,damage=damage,
                               tell=(t-first)/60,slot=idx) for idx,(t,end,first,damage) in enumerate(sorted(slots))]
    return full


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sol',type=Path)
    parser.add_argument('game',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--runs',type=int,default=1000)
    args=parser.parse_args()
    sys.path[:0]=[str(args.sol.resolve()),str(args.game.resolve())]
    import simulate as sol
    import sync_fixtures
    from runtime import runtime
    from experience import LEVELS
    assert hashlib.sha256((args.sol/'simulate.py').read_text(encoding='utf8').encode()).hexdigest()==MODEL_SHA
    sync_fixtures.ROOT=str(args.game.resolve())
    def data(p):return json.loads(p.read_bytes())
    source=data(args.sol/'results.json')
    boss_id='original-tide-surveyor'
    model_boss=next(b for b in sync_fixtures.weekly_bosses() if b['id']==boss_id)
    spec=next(b for b in data(args.game/'content/weekly-boss-spawns.json')['weeklyBosses'] if b['id']==boss_id)
    base=sol.boss_enemy(model_boss,source['boss_overrides']['P2']['weekly|'+boss_id])
    vm,core=runtime()
    sample=vm.execute(READ_CAST)
    actual={}
    for stage,order in enumerate(spec['rotations'],start=1):
        for card in order:
            if card not in actual:
                zones=sample(core,LEVELS[29]['maple_reference_total_exp_to_reach'],stage,card)
                actual[card]=[dict(zone.items()) for zone in zones.values()]
    full = with_lua_windows(base, spec, actual)
    party=sol.party_for(30,'standard','duo',source['p2_rules'])
    assert [(a['atk'],a['maxhp']) for a in party]==[(153,426),(93,390)]
    adapted=calibrated_loop(sol)
    for seed in (123,124,125):
        assert adapted(seed,party,base,sol.A['skill_tiers']['average'])==sol.fight(seed,party,base,sol.A['skill_tiers']['average'])
    # Use the earlier four fixed-reaction seeds, from both endpoints of
    # the reaction band, to fit one attack-availability fraction per lag.
    # Exclude all per-cast validation seeds from fitting.
    training=Path(__file__).resolve().parents[1]/'evidence/p2-surveyor-reaction/hp60000'
    span=20
    fit={}
    for lag in (0,15,30):
        actual_damage=[]
        training_seeds=set()
        for reaction in (15,24):
            with gzip.open(training/f'r{reaction}-d{lag}.jsonl.gz','rt',encoding='utf8') as stream:
                for row in map(json.loads,stream):
                    r=row['result']
                    assert r['elapsedTicks']/60>span and row['setup']['bossHp']==60000
                    actual_damage.append(sum(e['amount'] for e in r['damageEvents'] if e['at']<=span and e['target']==99000001))
                    training_seeds.add(row['seed'])
        assert len(actual_damage)==8 and len(training_seeds)==4
        target=sum(actual_damage)/(span*len(actual_damage))
        candidates=[]
        for n in range(101):
            uptime=n/100
            model=dict(full,hp=60000,screenClock=True,inputLag=lag,uptime=uptime,measureDamage=True)
            rates=[adapted(seed,party,model,sol.A['skill_tiers']['average'],cap=span)['bossDamage']/span
                   for seed in sorted(training_seeds)]
            estimate=sum(rates)/len(rates)
            candidates.append({'uptime':uptime,'modelDps':estimate,'absError':abs(estimate-target)})
        fit[str(lag)]={'openingSeconds':span,'trainingSeeds':sorted(training_seeds),'webDps':target,
                       'tested':candidates,'closest':min(candidates,key=lambda c:c['absError'])}
    results={}
    for name,skill,hp in [('regular-60000','average',60000),('regular-80000','average',80000),('expert-60000','skilled',60000)]:
        tier=sol.A['skill_tiers'][skill]
        # The random combat draws are paired for all models within each skill.
        first=sol.condition_seed('surveyor-p2-phase-comparison|'+skill)
        seeds=[first*1000003+i for i in range(args.runs)]
        def run(enemy):
            return score([adapted(seed,party,dict(enemy,hp=hp),tier) for seed in seeds])
        results[name]={'solRefreshedSingleRotation':run(base),'actualPhasesAndZones':run(full),
                       'openingUptime':{str(lag):run(dict(full,screenClock=True,inputLag=lag,uptime=fit[str(lag)]['closest']['uptime'])) for lag in (0,15,30)},
                       'reactionAndInput':{str(lag):run(dict(full,screenClock=True,inputLag=lag)) for lag in (0,15,30)}}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps({'modelSourceSha256':MODEL_SHA,'calibration':'game timings and per-cast input delays',
                                   'openingFit':fit,'actualWarnings':actual,'phases':spec['rotations'],'thresholds':spec['thresholds'],
                                   'conditions':results},indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(results)


if __name__=='__main__':
    main()
