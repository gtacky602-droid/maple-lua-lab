"""Change one chapter stat at a time before placement, keeping the player and all inputs fixed."""
from argparse import ArgumentParser
from pathlib import Path
import json
import sys
from measure_p2_chapter import BOSS, NODE, trial, write
from measure_p2_chapter_retreat import RETREAT_SEEDS

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from runtime import native, runtime

CASES={
    'fixed-P2':(86600,67),
    # 86,600 * 210s / 259.3s for the observed ranged-position kill, rounded to 1,000.
    'hp-only':(70000,67),
    # Six contact hits to deplete 268 HP instead of four.
    'contact-only':(86600,45),
}

def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--seeds',type=int,default=10,choices=range(1,11))
    args=parser.parse_args()
    folder=ROOT/'evidence/p2-chapter-control'
    earned=json.loads((folder/'earned-lv16.json').read_bytes())
    originals=json.loads((folder/'ordinary-retreat.json').read_bytes())['rows']
    position_controls=json.loads((folder/'web-controls.json').read_bytes())['rows']
    originals+= [r for r in position_controls if r['skill']=='average' and
                 r['weaponTier']==4 and r['party']=='duo' and r['position']=='floor720']
    controls={(r['seed'],r['position']):r for r in originals}
    lua,core=runtime(p2_trial=True)
    lua.execute((ROOT/'tools/observe_chapter_contact.lua').read_text(encoding='utf8'))(core)
    chief,=[p for p in core.enemySpawns[NODE].values() if p.id==BOSS]
    experiments=[]
    for label,(hp,contact) in CASES.items():
        chief.hp,chief.contactDamage=hp,contact
        for position in ('retreat','floor720'):
            for seed in RETREAT_SEEDS[:args.seeds]:
                r=trial(core,lua,earned,seed,4,'duo','average',native,position,expected_chief=(hp,contact))
                prior=controls.get((seed,position))
                if label=='fixed-P2' and prior:
                    for k in ('result','seconds','damageToBoss','receivedDamage','bossHp'):
                        assert r[k]==prior[k], (seed,position,k,r[k],prior[k])
                experiments.append({'case':label,'hp':hp,'contactDamage':contact,
                    **{k:r[k] for k in ('seed','position','result','seconds','bossHp','lowestHp',
                                          'damageToBoss','receivedDamage','startingStats')}})
            subset=[r for r in experiments if r['case']==label and r['position']==position]
            print(label,position,sum(r['result']=='win' for r in subset),'/',len(subset),flush=True)
            write(args.out,{'frozenCases':CASES,'seedList':RETREAT_SEEDS[:args.seeds],
                            'potionCount':0,'rows':experiments})

if __name__=='__main__':
    main()
