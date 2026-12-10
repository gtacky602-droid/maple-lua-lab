"""Try walking after reaction plus input latency through a full solo WN02 cast."""
import argparse
import json
from pathlib import Path
from test_shouki_compact_cast_budget import setup
from tools.staged_weekly_test_support import staged_runtime


def check(gil,output,overlay):
    ctx,lua=staged_runtime(gil,overlay,('MapleLogic010',) if overlay else ())
    step=lua.eval("""function(C,s,w,x,first,dir)
      local a=s.actors[1];local hp=a.hp
      local low=hp
      for t=1,263 do
       local keys={}
       if t>=first and t<first+20 then keys[dir<0 and 'left' or 'right']=dir~=0 end
       C.step(s,1/60,keys)
       assert(w.cast.t==t)
       low=math.min(low,a.hp)
      end
      return hp,low,a.x
    end""")
    rows=[]
    for center in (240,480,720):
        for offset in (-45,-44,-1,0,1,44,45):
            x=center+offset
            def play(first,direction):
                s,w,spec=setup(ctx,lua,'WN02',x)
                return step(ctx.C,s,w,x,first,direction)
            hp,low,_=play(1,0)
            for reaction in (15,24):
                for lag in (0,15,30):
                    first=1+reaction+lag
                    safe=low==hp
                    route=0 if safe else None
                    if not safe:
                        for direction in (1,-1):
                            start,end,_=play(first,direction)
                            if end==start: route=direction;break
                    rows.append(dict(x=x,target=center,reaction=reaction,latency=lag,firstInput=first,
                                     staticHP=low,route=route))
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(rows,separators=(',',':'))+'\n',encoding='utf8')
    print(len(rows),sum(r['route'] is not None for r in rows),'unhurt')
    assert all(r['route'] is not None for r in rows)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',type=Path);p.add_argument('out',type=Path);p.add_argument('--overlay',type=Path)
    a=p.parse_args();check(a.stage.resolve(),a.out,a.overlay)
