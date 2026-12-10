from concurrent.futures import ThreadPoolExecutor
import argparse,gzip,itertools,json,subprocess,sys
from pathlib import Path
from loom_overtime import OUT

SEEDS=(222497079,1154207361,187520409)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--sol',type=Path,required=True)
    p.add_argument('--hp',type=int,choices=(253600,228240,140000),default=253600)
    p.add_argument('--workers',type=int,default=1)
    p.add_argument('--seed',type=int,choices=SEEDS)
    o=p.parse_args()
    def job(condition):
        seed,party,r,d=condition
        name=f'{party}-r{r}-d{d}-{seed}.json.gz'
        if o.hp==228240:
            prior=json.loads(gzip.decompress((OUT/'visible-walk/253600'/name).read_bytes()))['result']
            if prior['simulatedSeconds']<=480:return
        cmd=[sys.executable,'-X','utf8',str(Path(__file__).with_name('loom_visible_walk.py')),'--sol',str(o.sol),'--hp',str(o.hp),'--party',party,'--reaction',str(r),'--delay',str(d),'--seed',str(seed)]
        subprocess.run(cmd,check=True)
    conditions=itertools.product((o.seed,) if o.seed else SEEDS,('beidou','solo'),(15,24),(0,15,30))
    with ThreadPoolExecutor(o.workers) as workers:list(workers.map(job,conditions))
if __name__=='__main__':main()
