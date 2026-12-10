"""Exercise Signora's frame between lethal damage, party handoff and return."""
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experience import LEVELS
from runtime import runtime

TRIAL = """
return function(C, xp, duel)
 local uid='boss-29050101'
 local s=C.new(12)
 C.action(s,'story_start');C.grantExp(s,xp,'quest')
 C.enterStoryNode(s,'inazuma-town');C.enterStoryNode(s,'signora-ten-shrine-arena')
 local w,spec=C.currentWeeklyBoss(s)
 assert(w and w.primary and spec.id==uid)
 local x=spec.temperature.deviceX[1]
 local a,b=s.actors[1],s.actors[2]
 a.x,b.x=x,x
 local result={}
 local function read(label)
  local v=C.frame(s,'sprite','h64c32').weeklyBoss
  return {label=label,hpA=a.hp,hpB=b.hp,enabled=v.deviceEnabled,hasCue=v.deviceCue~=nil,
   bossHp=w.primary.hp,stage=v.signoraStage,returns=s.returns}
 end
 result[#result+1]=read('both-alive')
 a.hp=0; result[#result+1]=read('partner-alive')
 a.hp,b.hp=1,0; result[#result+1]=read('traveler-alive')
 if duel then
  a.x=w.primary.x-30;a.inv=0
  for t=1,1800 do
   C.step(s,1/60,{})
   if a.hp<=0 and b.hp<=0 then
    result[#result+1]=read('lethal');result[#result].tick=t
    C.step(s,1/60,{})
    local f=C.frame(s,'sprite','h64c32')
    result[#result+1]={label='return',node=s.story.node,returns=s.returns,hpA=a.hp,hpB=b.hp}
    return result
   end
  end
  error('The live attack did not produce a pre-return frame')
 end
 a.hp=0
 for _,key in ipairs({'cryo','pyro','transform'}) do
  w.stage=key
  result[#result+1]=read(key..'-no-survivors')
 end
 return result
end
"""

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--gil',type=Path)
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    if args.gil:
        from audit_capitano_close_timing import packed_runtime
        ctx,vm=packed_runtime(args.gil,args.gil.parent,args.gil.stem)
        core=ctx.C
    else:
        vm,core=runtime()
    trial=vm.execute(TRIAL)
    tests={}
    for name,duel in [('roster',False),('live',True)]:
        rows=[dict(r.items()) for r in trial(core,LEVELS[43]['maple_reference_total_exp_to_reach'],duel).values()]
        tests[name]=rows
        assert [r['enabled'] for r in rows[:3]] == [True, True, True]
        if not args.gil:
            assert all(r['hasCue'] for r in rows[:3])
        for row in rows[3:]:
            if row['label'] != 'return':
                assert row['hpA'] == row['hpB'] == 0
                assert not row['enabled'] and not row['hasCue']
        if duel:
            lethal, returned = rows[-2:]
            assert lethal['label'] == 'lethal' and lethal['returns'] == 0
            assert returned['returns'] == 1 and returned['node'] == 'inazuma-town'
            assert returned['hpA'] == returned['hpB'] == 140
    if args.out:
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(json.dumps(tests,ensure_ascii=False,indent=2)+'\n','utf8')
    print({name:[(r['label'],r.get('enabled'),r.get('tick')) for r in rows] for name,rows in tests.items()})

if __name__=='__main__':
    main()
