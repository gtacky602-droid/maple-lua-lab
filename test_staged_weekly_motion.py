"""Smoke-test two patched native Lua modules against an authentic baseline readback.

The lab hardware export is a separate step: this test swaps the two sources in
the established native-script harness only after it checks the original bytes.
"""
import argparse
import json
import sys
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from experience import LEVELS
from runtime import ROOT, native

parser=argparse.ArgumentParser()
parser.add_argument('baseline',type=Path,help='existing MAPLE_Rxxx.gil')
parser.add_argument('patched',type=Path,help='output of test_native_weekly_motion.mjs')
parser.add_argument('output',type=Path)
args=parser.parse_args()
base=args.baseline.resolve()
patched=args.patched.resolve()
outputs=base.parent.parent
sys.path.insert(0,str(outputs/'maple-native-r393-companion-ai'))
import verify_readback as harness
harness.GIL=base
harness.ROOT=base.parent/'work'/base.stem
driver=harness.OLD_HARNESS/'verify.py'
original=Path.read_text
def load(use_patch):
    def prepare(path,*a,**kw):
        source=original(path,*a,**kw)
        if path!=driver: return source
        anchor='ctx=lua.eval('
        assert source.count(anchor)==1
        source=source.replace(anchor,'lua.execute("""\nfunction script:RegisterServerSignalHandler() end\nfunction script:UnregisterServerSignalHandler() end\nfunction game.ServerSignal() local m={} function m:AddInt() end function m:AddIntList() end function m:AddString() end function m:SendSignal() end return m end\n""")\n'+anchor)
        if use_patch:
            anchor='    lua.execute(code)(ctx)'
            assert source.count(anchor)==1
            source=source.replace(anchor,"    if m in ('MapleLogic005','MapleLogic009'): code=(Path("+repr(str(patched))+")/(m+'.lua')).read_bytes()\n"+anchor)
        return source
    with patch.object(Path,'read_text',prepare):
        return harness.load()

def observe(ctx,lua,boss,move,times):
    row=next(x for x in json.loads((ROOT/'content/weekly-boss-spawns.json').read_text(encoding='utf8'))['weeklyBosses'] if x['controller']==boss)
    C=ctx.C
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[(24 if boss=='andrius' else 20)-1]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'mond-town')
    C.action(s,'story_accept:'+boss+'-weekly-commission')
    C.enterStoryNode(s,row['node'])
    w=s.weeklySlots[row['id']]
    w.phase='combat'
    if boss=='andrius': w.awakened,w.transitioned,w.stage=True,True,'P2'
    m=row['moves'][move]
    w.cast=lua.table_from(dict(move=m,tick=0,origin=w.primary.x,originY=w.primary.y,dir=1,variant='melee',
        total=m['total'],seen=[{},{},{}],counts={},bolts={}),recursive=True)
    s.actors[2].hp=0
    a=s.actors[1]
    a.x,a.y,a.ground,a.inv=436,480,True,0
    result=[]
    for t in range(1,max(times)+1):
        C.step(s,1/60,lua.table())
        if t not in times: continue
        assert w.cast.move.id==move and w.cast.tick==t
        frame=C.frame(s,'sprite','legacy')
        draw=native(frame.draws)
        def digest(obj):
            return sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()
        body=[d for d in draw if boss+'-weekly-' in d.get('source','')]
        other=[d for d in draw if boss+'-weekly-' not in d.get('source','')]
        assert body
        r={'tick':t,'hp':a.hp,'bodySha256':digest(body),'bodyCommands':len(body),'restSha256':digest(other)}
        for p in ['legacy','h32c16']:
            rect=C.frame(s,'rect',p)
            r[p]=len(rect.draws)
        result.append(r)
    return result
states={}
for label,modified in [('baseline',False),('staged',True)]:
    ctx,lua=load(modified)
    states[label]={}
    for boss,move,times in [('dvalin','WD03',[39,75,90,130,180,232,257]),('andrius','WA10',[39,96,108,121,138,151,168,192])]:
        states[label][move]=observe(ctx,lua,boss,move,times)
for move in ['WD03','WA10']:
    for i,(a,b) in enumerate(zip(states['baseline'][move],states['staged'][move],strict=True)):
        assert (a['tick'],a['hp'],a['restSha256'])==(b['tick'],b['hp'],b['restSha256']),(move,a,b)
        assert (a['bodySha256']!=b['bodySha256'])==(0<i<len(states['staged'][move])-1),(move,a,b)
states['baselineGilSha256']=sha256(base.read_bytes()).hexdigest()
states['patchedLua']={p.name:sha256(p.read_bytes()).hexdigest() for p in patched.glob('*.lua')}
args.output.write_text(json.dumps(states,indent=2)+'\n',encoding='utf8')
