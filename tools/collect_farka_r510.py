"""Collect complete R510 Farka battles on a prespecified independent seed cohort."""
import argparse
import hashlib
import subprocess
import sys
from pathlib import Path


def seed_for(index):
    key = f'maple-boss-benchmark:{7244183+index}'.encode('ascii')
    return 1+int.from_bytes(hashlib.sha256(key).digest()[:8],'big')%2147483646


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-root',type=Path,required=True)
    parser.add_argument('--sol',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--reaction',type=int,required=True,choices=(15,24))
    parser.add_argument('--party', choices=('companion','solo'), default='companion')
    parser.add_argument('--all-keys',action='store_true')
    parser.add_argument('--indices',type=int,nargs='+',default=list(range(900,908)))
    parser.add_argument('--lags',type=int,nargs='+',choices=(0,15,30),default=[30,15,0])
    parser.add_argument('--display',choices=('r510','r523'),default='r510')
    parser.add_argument('--policy', choices=('near-edge','safe-edge'), default='near-edge')
    args=parser.parse_args()
    harness=Path(__file__).with_name('measure_p2_loom_cells.py')
    for lag in args.lags:
        for index in args.indices:
            seed=seed_for(index)
            destination=args.out/f'r{args.reaction}-d{lag}'/str(index)
            subprocess.run([sys.executable,str(harness),'--game-root',str(args.game_root),
                            '--sol',str(args.sol),'--boss','farka','--stygian-mode','hard',
                            '--gear','ahead','--party',args.party,'--farka-cue',str(args.reaction),str(lag),
                            '--cue-policy',args.policy,'--farka-display',args.display,'--cue-skill','expert',
                            *(['--farka-all-keys'] if args.all_keys else []),
                            '--cap','240','--seed',str(seed),'--out',str(destination)],check=True)
