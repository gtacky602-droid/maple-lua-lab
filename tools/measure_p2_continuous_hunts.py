"""Measure kill XP through 120 seconds of uninterrupted real field combat."""
import argparse
import gzip
import json
import random
import sys
from pathlib import Path
from statistics import mean

from check_p2_gear_curve import ROOT, prepare
from runtime import native, runtime
from test_earned_hunts import CHASE

FIELDS = {13:('mond-town','sites-hunt-7092'), 38:('liyue-harbor','sites-hunt-7218')}
SEEDS = (3971, 15401, 41351, 97169)
SECONDS = 120


def play(vm, model, weapons, level, hub, node, seed):
    lua, core = vm
    who, state = prepare(vm, model, weapons, level, 'standard')
    core.enterStoryNode(state, hub)
    core.enterStoryNode(state, node)
    state.inventory.combatRng = seed
    for actor in state.actors.values():
        core.healActor(state, actor, actor.maxhp)
    initial = [(a.atk,a.hp) for a in state.actors.values()]
    enemy_hp = sorted({e.maxhp for e in state.enemies.values()})
    start = state.t
    xp = state.progression.killXp
    kills = state.kills
    initial_returns = state.returns
    chase = lua.eval(CHASE)
    events = lua.execute("""
        return function(C, observed)
            local previous, events = C.onKill, {}
            C.onKill = function(s,e,...)
                local before = s.progression and s.progression.killXp
                local level = s.progression and s.progression.level
                previous(s,e,...)
                if s==observed then
                    events[#events+1]={time=s.t,spawn=e.spawnId,level=level,enemyLevel=e.level,
                        maxhp=e.maxhp,xp=s.progression.killXp-before}
                end
            end
            return events, previous
        end""")(core,state)
    record, original = events
    seed_rng = random.Random(seed)
    try:
        while state.story.node == node:
            ticks = round((SECONDS - (state.t-start))*60)
            if ticks <= 0:
                break
            actor = state.actors[state.active]
            enemies = [e for e in state.enemies.values() if e.hp>0 and e.spawnId and not e.noRewards]
            target = min(enemies, key=lambda e:abs(e.x-actor.x)+2*abs(e.y-actor.y), default=None)
            if target is None:
                core.step(state,1/60,lua.table())
                continue
            # One ordinary J/K/L movement policy. Consider K/L every 12 ticks,
            # only with the target ahead and in range. Companions use the real AI.
            if abs(target.y-actor.y)<80 and abs(target.x-actor.x)<145 and (target.x-actor.x)*actor.dir>=0:
                if seed_rng.random()>=.15:
                    for key in ('skill2','skill1'):
                        if (actor.cd[key] or 0)<=0:
                            core.action(state,key)
            chase(core,state,target,min(ticks,12))
    finally:
        core.onKill = original
    rows = list(native(record) or [])
    gain = state.progression.killXp - xp
    assert state.kills-kills==len(rows) and gain==sum(r['xp'] for r in rows)
    defeats = state.returns-initial_returns
    assert defeats == int(state.story.node != node)
    elapsed = round(state.t-start,4)
    return {'level':level,'node':node,'seed':seed,'companion':who,'startingActors':initial,
            'spawnHP':enemy_hp,'kills':len(rows),'killXp':gain,'seconds':elapsed,
            'endLevel':state.progression.level,'endNode':state.story.node,'returns':defeats,
            'xpPerMinute':gain*60/elapsed,'killsPerMinute':len(rows)*60/elapsed,'events':rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    sys.path.insert(0,str(args.model.resolve()))
    import simulate as model
    raw = json.loads((args.model/'results.json').read_bytes())
    assert raw['fixtures_sha256_12']=='9f4ba84e6978'
    weapons = {r['id']:r for r in json.loads((ROOT/'content/weapon-settings.json').read_bytes())['items']}
    rows = []
    for variant in ('standard','P2'):
        vm = runtime(p2_trial=(variant=='P2'))
        for level,(hub,node) in FIELDS.items():
            group = [play(vm,model,weapons,level,hub,node,seed) for seed in SEEDS]
            rows.extend({'version':variant,**r} for r in group)
            print(variant,level,round(mean(r['killsPerMinute'] for r in group),2),
                  round(mean(r['xpPerMinute'] for r in group),2),flush=True)
    log = {'seeds':SEEDS,'seconds':SECONDS,'rows':rows}
    args.out.write_bytes(gzip.compress((json.dumps(log,ensure_ascii=False,separators=(',',':'))+'\n').encode(),mtime=0))


if __name__=='__main__':
    main()
