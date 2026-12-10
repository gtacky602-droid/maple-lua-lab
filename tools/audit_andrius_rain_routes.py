"""Search WA09 for an unharmed ordinary route from every floor and ledge start (report only, no assertion)."""
import sys,json
from pathlib import Path
from audit_wolf_charge_geometry import runtime
from audit_wolf_spin_inputs import setup
from check_andrius_leap_geometry import OUT
gil=Path(sys.argv[1])
vm,C,_=runtime(gil)
sim=vm.eval("""function(C,s,actor,begin,target,jumpAt,dodgeAt)
 local hits={}
 for t=1,230 do
  local input={}
  if t>begin and target then input.left=actor.x>target+2;input.right=actor.x<target-2 end
  if jumpAt and t==jumpAt then C.action(s,'jump') end
  if dodgeAt and t==dodgeAt and (input.left or input.right) then C.action(s,'dodge') end
  if jumpAt and t>=jumpAt and t<jumpAt+40 then input.jump=true end
  local before=actor.hp
  C.step(s,1/60,input)
  if actor.hp<before then hits[#hits+1]={t,actor.x,actor.y,before-actor.hp} end
 end
 return hits
end""")
def make(x,y):
    s,w,a=setup(C,vm,480,-1 if x<480 else 1,x,'WA09')
    w.stage,w.awakened='P2',True
    a.y=y
    return s,w,a
out={}
starts=[('floor',x,480) for x in range(40,921,20)]+[('ledge',x,356.8) for x in list(range(50,211,10))+list(range(754,915,10))]
for reaction,lag in [(24,0),(24,15),(24,30)]:
    begin=72+reaction+lag
    res=[]
    for place,x,y in starts:
        s,w,a=make(x,y);idle=[list(h.values()) for h in sim(C,s,a,begin,None,None).values()]
        ok=None;tried=0
        if idle:
            lo,hi=(20,940) if place=='floor' else ((42,214) if x<480 else (746,918))
            cands=sorted(range(lo,hi+1,8),key=lambda t:abs(t-x))
            cands=[t for t in cands if abs(t-x)<=260]
            for t in cands:
                s,w,a=make(x,y);tried+=1
                if not len(sim(C,s,a,begin,t,None)):ok=('walk',t);break
            if not ok:
                # also allow walking off the ledge / anywhere, or one jump at arrival of input
                for t in sorted(range(20,941,8),key=lambda t:abs(t-x)):
                    if abs(t-x)>300:continue
                    s,w,a=make(x,y)
                    if not len(sim(C,s,a,begin,t,None)):ok=('walkAny',t);break
            if not ok:
                for t in [x]+sorted(range(20,941,16),key=lambda t:abs(t-x))[:30]:
                    for j in (begin+1,begin+8,120,150,160):
                        if j<=begin:continue
                        s,w,a=make(x,y)
                        if not len(sim(C,s,a,begin,t,j)):ok=('jump',t,j);break
                    if ok:break
            if not ok:
                # walking plus one ordinary dodge two ticks after the input arrives
                for t in sorted(range(20,941,8),key=lambda t:abs(t-x)):
                    if abs(t-x)>300:continue
                    s,w,a=make(x,y)
                    if not len(sim(C,s,a,begin,t,None,begin+2)):ok=('dodge',t);break
        res.append([place,x,[h[:1]+h[3:] for h in idle],ok])
    out[f'{reaction}+{lag}']=res
    bad=[(r[0],r[1],r[2]) for r in res if r[2] and not r[3]]
    print(reaction,lag,'starts',len(res),'idle-hit',sum(bool(r[2]) for r in res),'walk-safe',sum(bool(r[3]) and r[3][0]=='walk' for r in res),
          'offsurface',sum(bool(r[3]) and r[3][0]=='walkAny' for r in res),'jump',sum(bool(r[3]) and r[3][0]=='jump' for r in res),'dodge',sum(bool(r[3]) and r[3][0]=='dodge' for r in res),'NO ROUTE',len(bad))
    for b in bad:print('   none:',b)
summary={k:dict(starts=len(v),idleHit=sum(bool(r[2]) for r in v),
    walkOnSameSurface=sum(bool(r[3]) and r[3][0]=='walk' for r in v),walkOffLedge=sum(bool(r[3]) and r[3][0]=='walkAny' for r in v),
    jump=sum(bool(r[3]) and r[3][0]=='jump' for r in v),walkPlusDodge=sum(bool(r[3]) and r[3][0]=='dodge' for r in v),noRouteFound=[[r[0],r[1],r[2]] for r in v if r[2] and not r[3]]) for k,v in out.items()}
(OUT/'wa09-routes.json').write_text(json.dumps(dict(stage=gil.stem,cueTick=72,strikes=[132,168,204],summary=summary,starts=out),indent=1)+'\n','utf8')
