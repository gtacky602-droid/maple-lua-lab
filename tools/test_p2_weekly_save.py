"""Exercise the encounter and real save decoder in both directions, including a waiting boss."""
import json
import sys
from copy import deepcopy
from pathlib import Path
from test_p2_trials_saved_gear import load, runtime, save, validate_save, ROOT

def main(source, output):
    base, trial = runtime(), runtime(p2_trial=True)
    key = 'boss-29020101'
    meta = json.loads((ROOT/'content/weekly-boss-spawns.json').read_bytes())
    boss = next(s for s in meta['weeklyBosses'] if s['id'] == key)
    old_hp = boss['hp']
    expected = [old_hp, 145700]
    source_save = validate_save(json.loads(source.read_bytes()))
    cases = []
    for n, vm in enumerate((base, trial)):
        core = vm[1]
        state = load(vm, source_save)
        core.enterStoryNode(state,boss['node'])
        slot = state.weeklySlots[key]
        assert slot.primary.maxhp==expected[n]
        slot.primary.hp-=7
        stored=save(vm,state)
        assert stored['weeklyBosses'][key]['hp']==old_hp
        for m, consumer in enumerate((base, trial)):
            resumed=load(consumer,stored).weeklySlots[key].primary
            assert (resumed.hp,resumed.maxhp)==(expected[m],expected[m])
            cases.append(dict(source=n,reader=m,status='unfinished',storedHP=old_hp,
                              before=slot.primary.hp,restoredHP=resumed.hp))
            waiting=deepcopy(stored)
            waiting['weeklyBosses'][key].update(hp=0,waitTicks=120)
            cold=load(consumer,validate_save(waiting))
            assert cold.weeklySlots[key].primary.hp==0
            wait=save(consumer,cold)['weeklyBosses'][key]
            assert (wait['hp'],wait['waitTicks'])==(0,120)
            cases.append(dict(source=n,reader=m,status='respawning',storedHP=0,restoredHP=0,waitTicks=120))
    output.write_text(json.dumps({'modes':['standard','P2-trial'],'cases':cases},indent=2)+'\n',encoding='utf8')
    print(len(cases),'cross-version weekly save checks passed')

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
