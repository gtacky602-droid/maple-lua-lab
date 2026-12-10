"""Trace all six reachable elements and capture fitted native pixels at each phase."""
import argparse
import gzip
import json
from pathlib import Path
from audit_native_azhdaha import FIXTURE
from audit_packed_roar import load_engine
from audit_surveyor_parts import native_image
from runtime import native

KEYS = ['WZ02','WZ02@2.pyro.electro','WZ02@2.hydro.cryo','WZ04','WZ04.infused@3.pyro.electro','WZ04.infused@3.hydro.cryo']
COLORS = {'#ff923e','#ffd470','#fff0a4','#54c9ec','#b6eeff','#e4fbff','#e5b4ff','#f8dcff','#be7cf3','#dff9ff','#9edcff','#67baed','#e0a34a','#ffe398','#fff3bd'}
def main():
    p=argparse.ArgumentParser()
    for key in ['base','overlay','out']:p.add_argument(key,type=Path)
    p.add_argument('--all-fit',action='store_true')
    a=p.parse_args(); a.out.mkdir(exist_ok=True,parents=True)
    vm,ctx=load_engine(a.base,a.overlay)
    view=(a.base/'MapleView.lua').read_text(encoding='utf8').split('local workshop,workshopIndex=nil,1')[0]
    vm.execute(view+'ctx.bindState=function(v)s=v end;ctx.fit=fitForeground;ctx.cold=function()lastWidth,lastBudget,probeIn=640,0,0 end\nend')(ctx)
    fixture=vm.eval(FIXTURE)
    spec=next(v for v in ctx.refs[547].values() if v.controller=='azhdaha')
    collect=vm.eval("""function(f,colors)
      local tips={};local body={};local active={}
      for _,d in ipairs(f.draws) do
       if d.kind=='rect' and colors[d.color] then tips[#tips+1]={d.x,d.y,d.w,d.h,d.color} end
       if d.kind=='rect' and (d.signoraTint==.66 or (d.color=='#ff885e' and d.signoraTint==.38)) then
        active[#active+1]={d.x,d.y,d.w,d.h}
       end
       if d.source=='azhdaha-idle-source-v1.png' then body[#body+1]={d.x,d.y,d.w,d.h} end
      end
      return tips,body,active
    end""")
    coverage=vm.eval("""function(runs,tips)
      local out={}
      for _,tip in ipairs(tips) do
       local x,y,w,h,color=table.unpack(tip)
       local px=0
       for _,r in ipairs(runs) do
        if r[5]==color then
         local overlap=math.max(0,math.min(x+w,r[1]+r[3])-math.max(x,r[1]))
         overlap=overlap*math.max(0,math.min(y+h,r[2]+r[4])-math.max(y,r[2]))
         px=px+overlap
        end
       end
       out[#out+1]=px
      end
      return out
    end""")
    colors=vm.table_from({c:True for c in COLORS})
    state=[];frames=[];samples=[];costs=[];visible=[]
    for k in KEYS:
        for side in [-1,1]:
            s,w,c,*_=fixture(ctx,spec,k,side)
            for tick in range(c.move.total):
                if tick:ctx.C.step(s,1/60,vm.table())
                assert tick==c.t
                f=ctx.C.frame(s,'sprite','h64c32')
                tips,body,active=collect(f,colors)
                state.append([k,side,tick,c.dir,c.element,c.floor,c.zone,w.primary.x,w.primary.y,w.primary.hp,s.actors[1].x,s.actors[1].hp])
                frames.append([k,side,tick,native(tips),len(body),native(active)])
                sample=tick in ([50,72,83,84,90,101,118,170,174,264] if k.startswith('WZ02') else [50,89,90,101,102,126,174])
                if sample or a.all_fit:
                    ctx.cold(); runs,width=ctx.fit(f,5504)
                    costs.append([k,side,tick,width,len(runs)])
                    if len(tips): visible.append([k,side,tick,native(coverage(runs,tips))])
                if sample:
                    name=f'{k}-{side}-{tick}.png'
                    samples.append([k,side,tick,width,len(runs),name])
                    if side==-1:native_image(runs,width).save(a.out/name)
    for name,rows in [('combat',state),('frames',frames),('samples',samples),('costs',costs),('visibility',visible)]:
        data=json.dumps(rows,separators=(',',':')).encode()
        (a.out/(name+'.json.gz')).write_bytes(gzip.compress(data,mtime=0))
    print(len(state),len(samples))
if __name__=='__main__':main()
