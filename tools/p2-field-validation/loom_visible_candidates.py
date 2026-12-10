"""Run the next HP level only after a paired slower-than-eight-minute observation."""
import argparse, concurrent.futures, gzip, json, subprocess, sys, time
from pathlib import Path
from loom_overtime import OUT
from loom_visible_matrix import SEEDS

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sol',type=Path,required=True);p.add_argument('--workers',type=int,default=1)
    o=p.parse_args();directory=OUT/'visible-walk'
    def observed(folder):
        result={}
        for f in folder.glob('*.json.gz'):
            try:r=json.loads(gzip.decompress(f.read_bytes()))['result']
            except (EOFError, OSError):continue
            if r['seed'] in SEEDS:result[f.name]=r
        return result
    def replay(hp,r):
        cmd=[sys.executable,'-X','utf8',str(Path(__file__).with_name('loom_visible_walk.py')),'--sol',str(o.sol),'--hp',str(hp),'--party',r['party'],'--reaction',str(r['timingProfile']['reaction']),'--delay',str(r['timingProfile']['delay']),'--seed',str(r['seed'])]
        subprocess.run(cmd,check=True)
    tasks={}
    with concurrent.futures.ThreadPoolExecutor(o.workers) as workers:
        while True:
            for k,future in list(tasks.items()):
                if future.done():future.result();del tasks[k]
            base=observed(directory/'253600');first=observed(directory/'228240');second=observed(directory/'177520')
            pending=[]
            for group,next_hp,done in ((first,177520,second),(base,228240,first)):
                for name,r in sorted(group.items()):
                    if r['simulatedSeconds']>480 and name not in done and (next_hp,name) not in tasks:
                        pending.append(((next_hp,name),r))
            for k,r in pending[:o.workers-len(tasks)]:tasks[k]=workers.submit(replay,k[0],r)
            if len(base)==36 and not tasks and not pending:break
            time.sleep(8)
if __name__=='__main__':main()
