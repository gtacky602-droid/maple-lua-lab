"""Exercise the packed damage boundary at the first tick of every WS07/WS14 window."""
import argparse
import json
from pathlib import Path
from audit_native_signora import TRACE,create
from audit_packed_roar import load_engine
from runtime import native

parser=argparse.ArgumentParser()
parser.add_argument("before",type=Path)
parser.add_argument("after",type=Path)
parser.add_argument("out",type=Path)
args=parser.parse_args()

def observe(base, overlay):
    normal,ctx,spec=create(base,overlay)
    lua,testctx=load_engine(base,overlay)
    testctx.bindState=lua.eval("function(s) end")
    testspec=next(s for s in testctx.refs[547].values() if s.controller=="signora")
    start="  if t>0 then C.step"
    assert TRACE.count(start)==1
    trace=TRACE.replace("walk,stride)","walk,stride,probe,x,y)").replace(start,"""  if t==probe then
   a.x,a.y,a.ground,a.vy,a.inv=x,y,true,0,0
   local hp=a.hp
   C.step(s,1/60,{})
   return hp-a.hp
  end
"""+start)
    hit=lua.eval(trace)
    rows=[]
    for key in ("WS07","WS14"):
        for side in (-1,1):
            state,_=normal(ctx,spec,key,side,False,0)
            frames=native(state)
            for window in spec.moves[key].windows.values():
                tick=window[1]
                left,right,top,bottom=frames[tick][4]
                for label,x,expected in (("left-outside",left-10,False),("left-touch",left-9,True),
                                         ("inside",(left+right)/2,True),("right-touch",right+9,True),
                                         ("right-outside",right+10,False)):
                    damage=hit(testctx,testspec,key,side,False,0,tick,x,bottom)
                    rows.append(dict(move=key,side=side,tick=tick,label=label,x=x,y=bottom,
                                     left=left,right=right,damage=damage))
                    assert (damage>0)==expected,(rows[-1],expected)
    return rows

old=observe(args.before,args.before)
new=observe(args.before,args.after)
assert old==new
args.out.write_text(json.dumps(new,indent=2)+"\n",encoding="utf8")
print(len(new),"boundaries; contacts",sum(r["damage"]>0 for r in new))
