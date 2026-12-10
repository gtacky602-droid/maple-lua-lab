"""Replay actual older Web saves on both runtimes, including earned flower/feather equipment."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from runtime import native, runtime
from savegame import validate_save

SAVES = (
    'mondstadt-fresh-route/lv9-save.json', 'mondstadt-fresh-route/lv16-save.json',
    'mondstadt-fresh-route/lv18-save.json', 'mondstadt-fresh-route/liyue-save.json',
    'liyue-fresh-route/inazuma-save.json', 'inazuma-fresh-route/sumeru-save.json',
    'sumeru-fresh-route/fontaine-save.json',
)

def load(vm, data):
    lua, core = vm
    return core.restore(lua.table_from(deepcopy(data), recursive=True), 12)

def save(vm, state):
    return validate_save(native(vm[1].checkpoint(state)))

def stats(state):
    return [{'hp': a.hp, 'maxHP': a.maxhp, 'atk': a.atk} for a in (state.actors[1], state.actors[2])]

def verify(old, trial, data, kind, source, digest):
    normal, amended = load(old, data), load(trial, data)
    normal_save, amended_save = save(old, normal), save(trial, amended)
    keys = ('active','companion','progression','story','inventory','loadout','weapons','endgame','mora','kills')
    for key in keys:
        assert normal_save.get(key) == amended_save.get(key), (kind, source, key)
    if 'partyCombat' in data:
        for name, actor in [('traveler',1),('companion',2)]:
            record = data['partyCombat'][name]
            expected = min(record['hp'], amended.actors[actor].maxhp)
            assert amended.actors[actor].hp == expected, (source, kind, name, amended.actors[actor].hp, expected)
            assert normal_save['partyCombat'][name]['cooldowns'] == amended_save['partyCombat'][name]['cooldowns']
        assert normal_save['partyCombat']['reserve'] == amended_save['partyCombat']['reserve']
    else:
        # Old saves without battle HP use the normal town/equipment restore;
        # a starter flower can leave the companion below maximum on both builds.
        assert all(0 < a['hp'] <= a['maxHP'] for a in stats(amended)), (source, kind, stats(amended))
    again = load(trial, amended_save)
    assert stats(again) == stats(amended)
    assert save(trial, again)['inventory'] == amended_save['inventory']
    return {'source':source,'sha256':digest,'case':kind,'level':amended.progression.level,
            'companion':amended.companion,'before':stats(normal),'after':stats(amended),
            'items':len(data['inventory']['items']),
            'equipped':sum(item.get('owner',0)>0 for item in data['inventory']['items'])}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('old_save_directory',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    old, trial = runtime(), runtime(p2_trial=True)
    cases=[]
    for relative in SAVES:
        raw=(args.old_save_directory / relative).read_bytes()
        digest=hashlib.sha256(raw).hexdigest()
        data=validate_save(json.loads(raw))
        cases.append(verify(old, trial, data, 'original', relative, digest))
        state=load(old, data)
        if state.campaign.zone=='town' and not any(item['owner'] for item in data['inventory']['items']):
            chosen=[]
            for slot in (1,2):
                pool=[i for i in state.inventory['items'].values() if i.slot==slot]
                if pool:
                    item=max(pool,key=lambda i: old[1].artifactStats(i))
                    old[1].action(state, 'artifact_equip:'+str(item.id))
                    assert item.owner==state.active
                    chosen.append(item.id)
            if chosen:
                prepared=save(old,state)
                cases.append(verify(old,trial,prepared,'equip-earned-items',relative,digest))
                # Edge cases use copies of this equipped checkpoint.
                for hp in (0,1):
                    case=deepcopy(prepared)
                    case['partyCombat']['traveler']['hp']=hp
                    cases.append(verify(old,trial,validate_save(case),'traveler-hp-'+str(hp),relative,digest))
        legacy=deepcopy(data)
        legacy.pop('partyCombat',None)
        cases.append(verify(old,trial,validate_save(legacy),'legacy-without-party-combat',relative,digest))
    args.out.parent.mkdir(exist_ok=True,parents=True)
    args.out.write_text(json.dumps(cases,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(len(cases),'save cases',len(SAVES),'source checkpoints')

if __name__=='__main__':
    main()
