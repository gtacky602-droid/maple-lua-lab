"""Compare the actual chapter HUD inputs, combat text and living actor HP in two readbacks."""
import argparse,gzip,hashlib,json
from pathlib import Path
from audit_packed_roar import load_engine
from audit_canopy_standard_cost import SIM
from runtime import native

def replay(base,overlay,fixture,case):
    vm,ctx=load_engine(base,overlay)
    vm.execute('return function(ctx)ctx.bindState=function()end end')(ctx)
    q=next(s for s in fixture.read_text(encoding='utf8').splitlines() if s.startswith('local rectAuditCases='))
    item=next(s for s in vm.execute('return '+q.split('=',1)[1]).values() if s.id==('LanternShell' if case=='LanternClose' else case))
    item.approach=case=='LanternClose'
    code=SIM.split(' local poseNames={}')[0]+"""
 local output={}
 for tick=1,limit do
  local f=C.frame(s,'sprite','h64c32')
  local hud=assert(f.storyContest)
  local text={}
  for _,d in ipairs(f.draws) do
   if d.kind=='text' then text[#text+1]={d.x,d.y,d.text,d.size,d.color} end
  end
  local e=s.enemies[1]
  output[#output+1]={hud.stage,hud.message or '',hud.bossPose or '',s.actors[1].hp,s.actors[2].hp,e and e.hp or -1,e and e.maxhp or -1,text}
  C.step(s,1/60,{})
 end
 return output
end"""
    return native(vm.eval(code)(ctx,item,1100))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ['base','overlay','fixture','out']:p.add_argument(arg,type=Path)
    a=p.parse_args()
    report={}
    for case in ['LanternShell','LanternClose','LanternFinal']:
        before=replay(a.base,a.base,a.fixture,case)
        after=replay(a.base,a.overlay,a.fixture,case)
        assert before==after and len(after)==1100
        unique={r[1] for r in after}
        report[case]={'frames':len(after),'sha256':hashlib.sha256(json.dumps(after,ensure_ascii=False,separators=(',',':')).encode()).hexdigest(),'distinctMessages':len(unique),'examples':sorted(unique)[:4],'first':after[0][:7],'last':after[-1][:7]}
    a.out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
