"""Regular player's ordinary inputs against visible Loom tells; optional paired HP-only trial."""
import argparse, gzip, hashlib, json, sys
from pathlib import Path
from loom_overtime import GAME, OUT, ORIGINAL

ROOT=Path(__file__).resolve().parents[2]
def exclusive_run(lock_path, operation):
    # Separate launchers can meet at the same seed. Windows releases the byte
    # lock if Chrome exits or its controlling worker is interrupted.
    import msvcrt
    with lock_path.open("a+b") as file:
        if not file.tell():file.write(b"0");file.flush()
        file.seek(0)
        try:msvcrt.locking(file.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:return
        try:operation()
        finally:file.seek(0);msvcrt.locking(file.fileno(),msvcrt.LK_UNLCK,1)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--sol',type=Path,required=True)
    p.add_argument('--party',choices=('beidou','solo'),required=True);p.add_argument('--reaction',type=int,choices=(15,24),required=True)
    p.add_argument('--delay',type=int,choices=(0,15,30),required=True);p.add_argument('--seed',type=int,required=True)
    p.add_argument('--hp',type=int,choices=(253600,228240,177520,140000),default=253600);o=p.parse_args()
    full_grid = o.hp==140000
    destination=OUT/('visible-grid' if full_grid else 'visible-walk')/str(o.hp)
    destination.mkdir(exist_ok=True,parents=True)
    name=f'{o.party}-r{o.reaction}-d{o.delay}-{o.seed}.json.gz'
    if (destination/name).exists():return
    if o.hp!=253600:
        same=json.loads(gzip.decompress((OUT/'visible-walk/253600'/name).read_bytes()))
        if not full_grid:
            assert same['result']['simulatedSeconds']>480,'selected overtime cohort needs a paired baseline above eight minutes'
        if o.hp==177520:
            prior=json.loads(gzip.decompress((OUT/'visible-walk/228240'/name).read_bytes()))
            assert prior['result']['simulatedSeconds']>480,'second reduction requires first candidate above eight minutes'
    base=(GAME/'tools/measure_p2_loom_cells.py').read_text('utf8')
    def replace(s,a,b):
        assert s.count(a)==1,a
        return s.replace(a,b)
    base=replace(base,'for skill,decision in [("novice",36),("regular",21),("expert",12)]:','for skill,decision in [("regular",21)]:')
    base=replace(base,'file=a.out/f"{skill}-{a.gear}-{a.party}.json.gz"','file=a.out/trialName')
    base=replace(base,'seed=222497079','seed=trialSeed')
    base=replace(base,'source=p2_web_trial.read_proposals','proposal["P2"]["hp"]=trialHp\nsource=p2_web_trial.read_proposals')
    base=replace(base,'compactFrames=True','compactFrames=True,timingProfile=dict(reaction=reaction,delay=delay)')
    base=replace(base,'a.out.mkdir(parents=True,exist_ok=True)',"""reference=json.loads(gzip.decompress((original/("regular-standard-"+a.party+".json.gz")).read_bytes()))
assert hashlib.sha256(script.encode()).hexdigest()==reference["driverSha256"]
sourceHash=hashlib.sha256(script.encode()).hexdigest()
script=script.replace("  const parityFrames=[]","  const loomCues=new Map(),loomTargets=[];let loomObjective=null;const parityFrames=[]")
script=script.replace("return {bossId,kind,skill,gear,party,seed,elapsedTicks","return {loomTargets,bossId,kind,skill,gear,party,seed,elapsedTicks")
anchor='    if(timingProfile && bossId==="xbalanque"){'
assert script.count(anchor)==1
script=script.replace(anchor,policy+"\\n"+anchor)
a.out.mkdir(parents=True,exist_ok=True)""")
    base=replace(base,'        result=dict(variant=', '        assert receipt["actors"]==reference["setup"]["actors"]\n        result=dict(originalDriver=sourceHash,actualBossHP=trialHp,variant=')
    sys.argv=[str(GAME/'tools/measure_p2_loom_cells.py'),'--game-root',str(GAME),'--sol',str(o.sol),'--out',str(destination),'--gear','standard','--party',o.party,'--cap','660']
    def run():
        if (destination/name).exists():return
        exec(compile(base,sys.argv[0],'exec'),dict(__name__='__main__',__file__=sys.argv[0],trialSeed=o.seed,trialName=name,trialHp=o.hp,original=ORIGINAL,reaction=o.reaction,delay=o.delay,policy=Path(__file__).with_name('loom_visible_walk.js').read_text('utf-8-sig')))
    exclusive_run(OUT/'work'/f'{o.hp}-{name}.lock',run)
if __name__=='__main__':main()
