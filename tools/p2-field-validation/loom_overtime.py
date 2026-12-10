"""Replay one censored trial with its pinned browser driver, and check the 600 s prefix."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "evidence/p2-loom-overtime"
ORIGINAL = ROOT / "evidence/boss-web-coverage/loom-trials"
REV = "b906e707"
PINS = {"beidou":1200, "solo":15000}
GAME = OUT/"work/game"
def unpack():
    GAME.mkdir(parents=True,exist_ok=True)
    with subprocess.Popen(["git","archive",REV,"*.py","*.js","*.lua","*.html","*.css","content","docs","assets/*.json","assets/*.zip","evidence/p2-web-five/proposals.json"],cwd=ROOT,stdout=subprocess.PIPE) as command:
        with tarfile.open(fileobj=command.stdout,mode="r|") as archive:
            archive.extractall(GAME,filter="data")
        assert command.wait()==0

def equivalent(original, observed):
    # Lua tables returned by different VM processes can enumerate the same fields in different orders.
    a=dict(original);b=dict(observed)
    for r in (a,b):
        r['opening']=dict(r['opening'])
        for name in ('keys','bossKeys'):
            r['opening'][name]=sorted(r['opening'][name])
    return [k for k in set(a)|set(b) if a.get(k)!=b.get(k)]

def replay(gear,party,sol):
    label="novice-"+gear+"-"+party
    reference=json.loads(gzip.decompress((ORIGINAL/(label+".json.gz")).read_bytes()))
    assert reference["result"]["outcome"]=="timeout" and reference["capSeconds"]==600
    cap=PINS[party]
    driver=(GAME/"tools/measure_p2_loom_cells.py").read_text("utf8")
    def change(src,old,new):
        assert src.count(old)==1,old
        return src.replace(old,new)
    driver=change(driver,'for skill,decision in [("novice",36),("regular",21),("expert",12)]:','for skill,decision in [("novice",36)]:')
    driver=change(driver,'a.out.mkdir(parents=True,exist_ok=True)',"""baseHash=hashlib.sha256(script.encode()).hexdigest()
assert baseHash==reference["driverSha256"]
script=script.replace("const parityFrames=[]","let checkpoint=null;const progression=[];const parityFrames=[]")
start=script.index("      return {bossId,kind,skill,gear,party,seed,elapsedTicks")
end=script.index("}: {})};",start)+len("}: {})};")
payload=script[start:end].replace("      return ","")
prefix="if(elapsedTicks%36000===0) progression.push([elapsedTicks,lastBossHp,a.hp,ally.hp,damageEvents.length,hurtEvents.length]);"
prefix+="if(elapsedTicks===36000){checkpoint="+payload+"checkpoint.outcome='timeout';checkpoint=structuredClone(checkpoint);await window.assertOriginal(checkpoint);}"
script=script[:start]+script[start:].replace("return {bossId","return {checkpoint,progression,bossId",1)
script=script.replace("    if(outcome){","    "+prefix+"\\n    if(outcome){")
a.out.mkdir(parents=True,exist_ok=True)""")
    driver=change(driver,'    page.goto(', '    page.expose_function("assertOriginal",assert_original)\n    page.goto(')
    driver=change(driver,'        result=dict(variant=', '        assert receipt==reference["setup"] and proposal==reference["proposal"]\n        result=dict(originalDriver=baseHash,variant=')
    def assert_original(observed):
        differences=equivalent(reference["result"],observed)
        assert not differences,{k:[reference["result"][k],observed[k]] for k in differences}
        print(label,"600 seconds verified",flush=True)
    sys.argv=[str(GAME/"tools/measure_p2_loom_cells.py"),"--game-root",str(GAME),"--gear",gear,"--party",party,"--sol",str(sol),"--out",str(OUT/"extended"),"--cap",str(cap)]
    exec(compile(driver,sys.argv[0],"exec"),dict(__name__="__main__",__file__=sys.argv[0],reference=reference,assert_original=assert_original))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unpack",action="store_true")
    parser.add_argument("--gear");parser.add_argument("--party");parser.add_argument("--sol",type=Path)
    opt=parser.parse_args()
    if opt.unpack:unpack()
    else:replay(opt.gear,opt.party,opt.sol)
