"""Measure which ordinary jump inputs clear the full first low pulse in the actual Lua runtime."""
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from runtime import runtime
from experience import LEVELS

TRIAL="""
return function(C,exp,key,send,x)
 local s=C.new(12)
 C.action(s,'story_start'); C.grantExp(s,exp,'quest'); C.enterStoryNode(s,'liyue-harbor')
 C.action(s,'story_accept:surveyor-inspection'); C.enterStoryNode(s,'tide-calibration-hall')
 local slot=s.weeklySlots['original-tide-surveyor']
 local _,spec=C.currentWeeklyBoss(s)
 local stage=key=='TS07' and 3 or 1
 slot.intro,slot.stage,slot.transition=0,stage,0
 for index,id in ipairs(spec.rotations[stage]) do if id==key then slot.sequence=index;break end end
 local a=s.actors[1];s.actors[2].hp=0
 a.x,a.y,a.vy,a.ground,a.inv=x,480,0,true,0
 C.step(s,1/60,{})
 local cast=slot.cast;assert(cast.move.id==key)
 local b=cast.zones[1]
 local first,landed,tookOff,lastUnsafe
 local hp=a.hp
 for _=1,b.untilTick do
  local t=cast.tick
  if not first then
   local f=C.frame(s,'sprite','h48c32')
   local shown=f.weeklyBoss.zones and f.weeklyBoss.zones[1]
   if shown and not shown.active and shown.left==b.left and shown.right==b.right then first=t end
  end
  if t==send then C.action(s,'jump') end
  C.step(s,1/60,{jump=t>=send and send>=0})
  if not tookOff and not a.ground then tookOff=t+1 end
  if tookOff and a.ground and not landed then landed=t+1 end
  if a.y>b.top and a.y-50<b.bottom then lastUnsafe=t+1 end
 end
 assert(first and (send<0 or tookOff))
 return {first=first,impact=b.at,finish=b.untilTick,damage=hp-a.hp,tookOff=tookOff,lastUnsafe=lastUnsafe}
end
"""

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    vm,core=runtime()
    trial=vm.execute(TRIAL)
    output={}
    for key in ("TS03","TS07"):
        stand=dict(trial(core,LEVELS[29]["maple_reference_total_exp_to_reach"],key,-1,480).items())
        assert stand["damage"]>0
        cases=[]
        for tick in range(1,stand["impact"]+1):
            reading=dict(trial(core,LEVELS[29]["maple_reference_total_exp_to_reach"],key,tick,480).items())
            cases.append(dict(send=tick,damage=reading["damage"],tookOff=reading["tookOff"]))
        safe=[q["send"] for q in cases if q["damage"]==0]
        assert safe and safe==list(range(min(safe),max(safe)+1))
        conditions=[]
        for reaction in (15,24):
            for lag in (0,15,30):
                earliest=stand["first"]+reaction+lag
                windows=[q for q in safe if q>=earliest]
                conditions.append(dict(reaction=reaction,lag=lag,firstInput=earliest,
                                       permitted=[min(windows),max(windows)] if windows else None,
                                       marginTicks=max(safe)-earliest))
        output[key]=dict(stand=stand,validJump=[min(safe),max(safe)],delays=conditions,inputs=cases)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(output,indent=2)+"\n",encoding="utf8")
    print([(k,v["stand"],v["validJump"],v["delays"][-1]) for k,v in output.items()])
if __name__=="__main__":main()
