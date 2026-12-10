"""Check FK04 outlines against the real damage callback and replay delayed ordinary inputs."""
import argparse,gzip,json,math,shutil,sys,tempfile
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from runtime import native,runtime
from experience import LEVELS
from test_weekly_composed_tiles import instrument
from check_signora_ground_art import rgba_foreground

OUT=ROOT/'evidence/boss-geometry/farka-cross'
XP=LEVELS[41]['maple_reference_total_exp_to_reach']
COLORS=['#d2a65a','#ffad73','#80e8d7']
SHAPES=[(.15,.15,1.5,1.65,.18),(.2,1.55,1.6,.2,.18)]

def hook(source,old,var):
    assert source.count(old)==1,old
    return source.replace(old,old+f"\n if c.key=='FK04' then c.sampleTicks=c.sampleTicks or {{}};c.sampleTicks[c.t]=c.sampleTicks[c.t] or {{}};c.sampleTicks[c.t][#c.sampleTicks[c.t]+1]={{i,{var}.x,{var}.y,{var}.direction,{var}.u0,{var}.v0,{var}.u1,{var}.v1,{var}.radius}} end\n")

def engine(gil):
    if not gil:
        read=Path.read_text
        def inject(p,*args,**kw):
            s=read(p,*args,**kw)
            return hook(s,'local area=M.geometry(r,c,i)','area') if p==ROOT/'stygian-farka-moves.lua' else s
        with patch.object(Path,'read_text',inject):vm,C=runtime()
        ctx=keep=None
    else:
        rb=gil.parent/'work'/gil.stem/'work/readback'
        keep=tempfile.TemporaryDirectory();overlay=Path(keep.name)
        shutil.copyfile(rb/'MapleView.lua',overlay/'MapleView.lua')
        p=rb/'MapleLogic013.lua'
        (overlay/p.name).write_text(hook(p.read_text('utf8'),'local V=M.geometry(r,c,i)','V'),'utf8')
        ctx,vm,other=instrument(gil,overlay);C=ctx.C;keep=(keep,other)
    return C,vm.execute((ROOT/'tools/probe_farka_cross.lua').read_text('utf8')),ctx,(vm,keep)

def masks(row):
    x,y,d,u=row['x'],row['y'],row['facing'],row['unit']
    ox=min(row['board'][1]-32,max(row['board'][0]+32,x+d*.2*u));oy=y
    # The clipped capsule condition also appears in G.bodyContact's bounding-box test.
    top,base=max(0,int(y-2*u)-1),min(540,math.ceil(y+.3*u)+1)
    left=max(0,int(ox-2*u)-2);right=min(960,math.ceil(ox+2*u)+2)
    Y,X=np.mgrid[top:base,left:right]+.5
    output={}
    for i,parts in enumerate(SHAPES):
        u0,v0,u1,v1,r=parts;x0,x1=ox+d*u0*u,ox+d*u1*u;y0,y1=oy-v0*u,oy-v1*u
        dx,dy=x1-x0,y1-y0
        q=np.clip(((X-x0)*dx+(Y-y0)*dy)/(dx*dx+dy*dy),0,1)
        dist=(X-x0-q*dx)**2+(Y-y0-q*dy)**2
        clip=(X>=row['board'][0])&(X<=row['board'][1])
        output[i+1]=(dist<=(r*u)**2)&(dist>((r*u)-2)**2)&clip
    return output,(left,top,right,base),ox,oy

def inspect(rows,old,photos,name):
    cache={};active=[];peak=0;beforeFirst=None;stable=set()
    for row in rows:
        age=row['age']
        if 'x' not in row:assert not row['rects'];continue
        windows=row['windows']
        key=(row['x'],row['y'],row['facing'],row['unit'])
        if key not in cache:cache[key]=masks(row)
        per,box,ox,oy=cache[key]
        left,top,right,base=box
        risk=[i+1 for i,w in enumerate(windows) if w[0]<=age<w[1]]
        assert row['risks']==risk or not row['risks'] and not risk
        assert [v[0] for v in row['sample']]==risk
        for i,x,y,d,*g in row['sample']:
            assert tuple(g)==SHAPES[i-1] and abs(x-ox)<1e-6 and y==oy and d==row['facing']
        if risk:active.append(age)
        expected=np.zeros((base-top,right-left),np.uint8)
        for i in [k for k in (1,2) if k not in risk]+risk:
            if age<windows[i-1][1]:expected[per[i]]=i+1 if i in risk else 1
        actual=np.zeros_like(expected)
        for x,y,w,h,color in row['rects']:
            x,y,w,h=round(x)-left,round(y)-top,round(w),round(h)
            actual[y:y+h,x:x+w]=1+COLORS.index(color)
        assert np.array_equal(expected,actual),(name,age,int(np.count_nonzero(expected!=actual)))
        peak=max(peak,len(row['rects']))
        if row.get('preview'):
            stable.add(tuple(row['preview'][:5]))
            if beforeFirst is None:beforeFirst=row['tick']
        if age==windows[0][0] and name not in photos:
            palette=np.asarray([[32,38,49],[210,166,90],[255,173,115],[128,232,215]],dtype='uint8')
            photos[name]=Image.fromarray(palette[actual]).resize((actual.shape[1]*2,actual.shape[0]*2),Image.Resampling.NEAREST)
    assert len(stable)==1,(name,stable)
    for a,b in zip(old,rows,strict=True):
        # With the immobile recipient, direction, position, HP and actual samples must remain exact.
        assert (a['hp'],a['bx'],a['by'],a['age'],a['sample'])==(b['hp'],b['bx'],b['by'],b['age'],b['sample']),(name,b['tick'],a,b)
    return dict(frames=len(rows),failedTicks=0,activeTicks=active,maxCueRectangles=peak,firstCue=beforeFirst)

def run(before,after):
    OUT.mkdir(parents=True,exist_ok=True)
    envs={k:engine(g) for k,g in [('old',before),('packed',after),('web',None)]}
    cases={};latencies=[];photos={};fitted={};browser={}
    def test(ver,kind,x,side,dist,place,r,d,policy,full):
        C,probe,ctx,_=envs[ver]
        def snap(t,age,f):
            tag=f'{ver}-{kind}-{side}-{age}'
            if ctx:
                runs,width=ctx.fitForeground(f,5504)
                assert len(runs)<=5504
                counts={c:sum(1 for p in runs.values() if p[5]==c) for c in COLORS}
                fitted[tag]=dict(runs=len(runs),width=width,colorRuns=counts)
                if ver=='packed':assert any(counts.values()),(tag,'hidden')
                im=rgba_foreground(runs,width)
                im.save(OUT/(tag+'.png'))
            elif ver=='web':browser[tag]=native(f)
        save=snap if full and x==480 and side==1 else None
        return native(probe(C,XP,kind,x,side,dist,place,r,d,policy,full,save))
    for kind in ('solo','chain'):
        for x,side in ((480,-1),(480,1),(75,-1),(885,1)):
            name=f"FK04-{'L' if side<0 else 'R'}-{kind}-{x}"
            fixed={v:test(v,kind,x,side,78,'ground',24,30,'idle',True) for v in envs}
            a,b,w=[fixed[k] for k in ('old','packed','web')]
            assert b==w,(name,'packed vs Web')
            row=inspect(b['frames'],a['frames'],photos,name)
            for k in ('first','last','hits','finalHP'):assert a[k]==b[k],(name,k)
            row.update(lead=b['first']-b['cue'],oldLead=a['first']-a['cue'],controlHits=b['hits'])
            cases[name]=row
        for origin,side in ((480,-1),(480,1),(75,-1),(885,1)):
            for dist,place in [(25,'ground'),(75,'ground'),(128,'ground'),(168,'ground'),(82,'air'),(100,'platform')]:
                for react in (15,24):
                    for lag in (0,15,30):
                        for pol in ('walk','walk-jump','walk-dodge'):
                            states={v:test(v,kind,origin,side,dist,place,react,lag,pol,False) for v in envs}
                            assert states['packed']==states['web']
                            for v in states:states[v].pop('frames')
                            del states['web']
                            latencies.append([kind,origin,side,dist,place,react,lag,pol,states])
    for name,im in photos.items():im.save(OUT/(name+'-mask.png'))
    (OUT/'results.json').write_text(json.dumps(dict(cases=cases,fitted=fitted),indent=2)+'\n','utf8')
    (OUT/'input-traces.json.gz').write_bytes(gzip.compress(json.dumps(latencies,separators=(',',':')).encode(),mtime=0))
    (after.parent/'evidence/browser-frames.json.gz').write_bytes(gzip.compress(json.dumps(browser,separators=(',',':'),ensure_ascii=False).encode(),mtime=0))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('before','after'):p.add_argument(k,type=Path)
    a=p.parse_args();run(a.before,a.after)
