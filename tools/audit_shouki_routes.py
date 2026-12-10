"""Replay ordinary input patterns with 24 frames decision + 30 input latency, through recovery."""
import argparse
import json
from pathlib import Path
from audit_shouki_remaining import ROOT,GROUPS,VARIANTS
from tools.staged_weekly_test_support import staged_runtime
from test_shouki_compact_cast_budget import setup

def check(stage,overlay,out,old_wind=False):
    ctx,lua=staged_runtime(stage,overlay,('MapleLogic010',) if overlay else ())
    C=ctx.C;mod=ctx.modules['weekly-shouki']()(C)
    make=lua.execute((ROOT/'tools/measure_shouki_remaining.lua').read_bytes())
    run=lua.eval("""function(C,s,w,endAt,kind,dir,start)
      local a=s.actors[1];local min=a.hp;local first
      for t=1,endAt do
       local k={}
       if t>=start and kind~='idle' then
        local go=kind=='walk' or kind=='travel' or kind=='dash' or kind=='hop' or kind=='late-dash'
        if go and (kind=='travel' or kind=='late-dash' or t<start+60) then k[dir<0 and 'left' or 'right']=true end
        if (kind=='dash' and t==start+1) or (kind=='late-dash' and t==math.max(start+1,105)) then C.action(s,'dodge') end
        if (kind=='hop' and (t-start)%56==0) or (kind=='leap-stay' and t==math.max(start,97)) then C.action(s,'jump') end
       end
       C.step(s,1/60,k)
       if a.hp<min then min=a.hp;first=first or t end
      end
      return min,first or 0
    end""")
    results=[]
    moves=GROUPS['hands']+GROUPS['shots']+GROUPS['floor']
    for key in moves:
        for variant in VARIANTS.get(key,['normal']):
            for face in (-1,1):
                for offset in (48,147):
                    def play(kind,d):
                        s,w,spec=setup(ctx,lua,'WN01',300)
                        make(C,mod,None,None,s,w,spec,key,variant,face,True)
                        a=s.actors[1];a.x=480+face*offset
                        if variant=='upper':
                            a.ground=False
                        hp=a.hp
                        first=((120 if old_wind else 84) if key=='WN03' else 120 if key=='WN10' else 55)
                        return hp,run(C,s,w,int(spec.moves[key].total)-1,kind,d,first)
                    hp,(rest,hit)=play('idle',1)
                    route=None
                    if hp==rest:route=['idle',0]
                    else:
                        for kind in ('walk','travel','dash','hop','leap-stay','late-dash'):
                            for d in (face,-face):
                                if play(kind,d)[1][0]==hp:route=[kind,d];break
                            if route:break
                    results.append(dict(move=key,variant=variant,face=face,x=480+face*offset,
                                        firstInput=((120 if old_wind else 84) if key=='WN03' else 120 if key=='WN10' else 55),idleHP=rest,firstLoss=hit,unhurtRoute=route))
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(results,separators=(',',':'))+'\n',encoding='utf8')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',type=Path);p.add_argument('out',type=Path);p.add_argument('--overlay',type=Path)
    p.add_argument('--old-wind',action='store_true',help='Use R482 wind tell at t66')
    a=p.parse_args();check(a.stage.resolve(),a.overlay,a.out,a.old_wind)
