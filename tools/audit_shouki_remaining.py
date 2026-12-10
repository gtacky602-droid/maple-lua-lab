"""Run Shouki's regular/transition casts without changing their live hit or target functions."""
import argparse
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from runtime import native,runtime
from test_shouki_compact_cast_budget import setup
from test_weekly_composed_tiles import instrument,pixels

GROUPS={
 'hands':['WN01','WN04','WN05','WN09'],'shots':['WN03','WN10'],
 'floor':['WN11','WN12','WN13'],'states':['WN07','WN08','WN16','WN17']}
VARIANTS={'WN01':['pyro','cryo','suppressed'],'WN13':['lower','upper']}

def boxes(t):
    return sorted([list(row.values()) for row in t.values()])


def run(stage,overlay,group,out):
    out.mkdir(exist_ok=True,parents=True)
    cases={};shots=[];labels=[]
    with TemporaryDirectory() as folder:
        if stage:
            base=stage.parent/'work'/stage.stem/'work/readback'
            shutil.copyfile(base/'MapleView.lua',Path(folder)/'MapleView.lua')
            if overlay:shutil.copyfile(overlay/'MapleLogic010.lua',Path(folder)/'MapleLogic010.lua')
            ctx,lua,harness=instrument(stage,Path(folder));C=ctx.C
            factory=ctx.modules['weekly-shouki']()
        else:
            lua,C=runtime();ctx=type('Host',(),{'C':C})();factory=lua.execute((ROOT/'weekly-shouki.lua').read_bytes())
        controller=factory(C)
        listen=lua.execute((ROOT/'tools/shouki_arm_wave_probe.lua').read_bytes())(controller,bool(stage),True)
        make=lua.execute((ROOT/'tools/measure_shouki_remaining.lua').read_bytes())
        extent=lua.eval("""function(r) local l,t,h,b=1e5,1e5,-1e5,-1e5;for _,a in ipairs(r) do if a[5]=='#f8a9db' then
         l=math.min(l,a[1]);t=math.min(t,a[2]);h=math.max(h,a[1]+a[3]);b=math.max(b,a[2]+a[4]) end end
         if h>l then return l,t,h,b end end""")
        individual=lua.eval("""function(r,bs,width)
          local tol=2*960/width
          local extrema={}
          for i=1,#bs do extrema[i]={1e5,1e5,-1e5,-1e5} end
          local stray=0
          for _,a in ipairs(r) do if a[5]=='#f8a9db' then
           -- A compositor run covers a single row or a coalesced block of equal color.
           for i,b in ipairs(bs) do
            local l,t=math.max(a[1],b[1]-tol),math.max(a[2],b[2]-tol)
            local h,e=math.min(a[1]+a[3],b[3]+tol),math.min(a[2]+a[4],b[4]+tol)
            if l<h and t<e then local v=extrema[i]
             v[1]=math.min(v[1],l);v[2]=math.min(v[2],t);v[3]=math.max(v[3],h);v[4]=math.max(v[4],e) end
           end
           for y=a[2]+.75,a[2]+a[4],1.5 do for x=a[1]+.75,a[1]+a[3],1.5 do
            local valid=false
            for _,b in ipairs(bs) do if x>=b[1]-tol and x<=b[3]+tol and y>=b[2]-tol and y<=b[4]+tol then valid=true;break end end
            if not valid then stray=stray+1 end
           end end
          end end
          local miss=0
          for i,b in ipairs(bs) do local v=extrema[i]
           miss=math.max(miss,v[1]-b[1],v[2]-b[2],b[3]-v[3],b[4]-v[4]) end
          return miss*width/960,stray
        end""")
        for key in GROUPS[group]:
            for variant in VARIANTS.get(key,['normal']):
                for face,direction in [('L',-1),('R',1)]:
                    name=f'{key}-{variant}-{face}'
                    s,w,spec=setup(ctx,lua,'WN01',300)
                    step=make(C,controller,listen,ctx if stage else None,s,w,spec,key,variant,direction,bool(stage))
                    end=int(spec.moves[key].total)
                    row=dict(ticks=end-1,hits=[],failedTicks=[],warnings={},floorTicks=0,maxRects=0,minWidth=640,
                             maxVisibleExtentError=0,maxIndividualMissingPx=0,strayBeyondTwoPx=0,subpixelEdgeBoxes=0,unreadableTicks=[],exposureTransitions=[],sampledVisible=0,firstShotTell=None)
                    old=None
                    for t in range(1,end):
                        # Check the finalized image on every instant that could deal cast damage.
                        card=spec.moves[key]
                        attack=any(v[1]<=t<v[2] for v in card.windows.values()) or (key in ('WN03','WN10') and t>=card.launches[1])
                        fit=bool(stage) and (attack or t in (1,60,end-1))
                        hit,shown,warn,floors,stored,runs,width,open_,hp,tell=step(t,fit)
                        if tell and row['firstShotTell'] is None:row['firstShotTell']=t
                        expect,got=boxes(hit),boxes(shown)
                        if expect!=got or boxes(floors)!=boxes(stored):row['failedTicks'].append(t)
                        if len(floors):row['floorTicks']+=1
                        for start in warn.values():row['warnings'].setdefault(str(start),t)
                        if open_!=old:row['exposureTransitions'].append([t,open_]);old=open_
                        if expect:row['hits'].append(t)
                        if fit:
                            row['minWidth']=min(row['minWidth'],width);row['maxRects']=max(row['maxRects'],len(runs))
                            actual=extent(runs)
                            projected=[b for b in expect if round(b[2]*width/960)>round(b[0]*width/960)
                                       and round(b[3]*width/960)>round(b[1]*width/960)]
                            row['subpixelEdgeBoxes']+=len(expect)-len(projected)
                            missed,stray=individual(runs,lua.table_from(projected,recursive=True),width)
                            row['maxIndividualMissingPx']=max(row['maxIndividualMissingPx'],round(missed,3))
                            row['strayBeyondTwoPx']+=stray
                            if missed>2 or stray:row['unreadableTicks'].append(t)
                            if projected:
                                row['sampledVisible']+=1
                                edges=[min(b[0] for b in projected),min(b[1] for b in projected),max(b[2] for b in projected),max(b[3] for b in projected)]
                                if actual is None:row['unreadableTicks'].append(t)
                                else:
                                    error=max(abs(a-b)*width/960 for a,b in zip(actual,edges))
                                    row['maxVisibleExtentError']=max(row['maxVisibleExtentError'],round(error,3))
                                    if error>2:row['unreadableTicks'].append(t)
                            elif actual:row['unreadableTicks'].append(t)
                            if face=='L' and variant==VARIANTS.get(key,['normal'])[0] and (t==1 or (expect and len(row['hits'])==1)):
                                shots.append(pixels(runs,width).resize((320,180),Image.Resampling.NEAREST));labels.append(f'{key} t={t} {width}px')
                    cases[name]=row
        if stage:harness.cleanup()
    output=dict(stage=stage.stem if stage else 'Web',cases=cases)
    (out/(group+'.json')).write_text(json.dumps(output,separators=(',',':'))+'\n',encoding='utf8')
    if shots:
        board=Image.new('RGB',(640,200*((len(shots)+1)//2)));draw=ImageDraw.Draw(board)
        for i,im in enumerate(shots):
            x=320*(i%2);y=200*(i//2);board.paste(im,(x,y+20));draw.text((x+3,y+3),labels[i])
        board.save(out/(group+'.png'))
    print([(k,len(r['failedTicks']),len(r['unreadableTicks'])) for k,r in cases.items()],flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('group',choices=GROUPS);p.add_argument('out',type=Path)
    p.add_argument('--stage',type=Path);p.add_argument('--overlay',type=Path);a=p.parse_args()
    run(a.stage and a.stage.resolve(),a.overlay,a.group,a.out)
