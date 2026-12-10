"""Audit Ronova's live RN05/RN08 cues and the same delayed input before and after."""
import argparse,gzip,hashlib,json,shutil,subprocess,sys,tempfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from experience import LEVELS
from runtime import runtime,native
from test_weekly_composed_tiles import instrument,pixels

OUT=ROOT/'evidence/ronova-order19'
def stage(p):
    t=tempfile.TemporaryDirectory();overlay=Path(t.name)
    shutil.copyfile(p.parent/'work'/p.stem/'work/readback/MapleView.lua',overlay/'MapleView.lua')
    ctx,vm,tmp=instrument(p,overlay)
    return vm,ctx.C,ctx,(t,tmp)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--before',type=Path);ap.add_argument('--after',type=Path)
    ap.add_argument('--sheet',type=Path)
    args=ap.parse_args();assert bool(args.before)==bool(args.after)
    OUT.mkdir(exist_ok=True)
    if args.before:
        envs=[stage(args.before),stage(args.after)];mode='packed'
    else:
        source=subprocess.check_output(['git','show','ae7a758c:stygian-ronova-view.lua'],cwd=ROOT).decode()
        orig=Path.read_text
        with patch.object(Path,'read_text',lambda p,*a,**k:source if p==ROOT/'stygian-ronova-view.lua' else orig(p,*a,**k)):
            baseline=runtime()
        envs=[(*baseline,None,None),(*runtime(),None,None)];mode='web'
    probes=[vm.execute((ROOT/'tools/probe_ronova_order19.lua').read_text('utf8')) for vm,_,_,_ in envs]
    photos={};timeline={};comparisons={};latency=[]
    def case(key,x,side,reaction,delay,policy,full):
        tag=f'{key}-{x}-{side}-{reaction}-{delay}-{policy}'
        paired=[];peak=0;newFrames=[]
        for idx,((vm,C,ctx,_),probe) in enumerate(zip(envs,probes)):
            def capture(tick,frame,row):
                if ctx is None or x!=480:return
                rs,width=ctx.fitForeground(frame,5504)
                assert len(rs)<=5504
                img=pixels(rs,width).resize((960,540),Image.Resampling.NEAREST)
                if key=='RN05':
                    img=img.crop((int(row.mark)-66,115,int(row.mark)+66,300))
                else:
                    img=img.crop((0,240,960,510)).resize((480,135),Image.Resampling.NEAREST)
                photos.setdefault((key,policy,tick),[]).append(img)
                row.width=width;row.runs=len(rs)
            result=native(probe(ctx,C,LEVELS[199]['maple_reference_total_exp_to_reach'],key,x,side,reaction,delay,policy,full,capture if full and ctx else None))
            paired.append(result)
        left,right=paired
        meta=lambda v:{k:q for k,q in v.items() if k!='timeline'}
        assert meta(left)==meta(right),(tag,'HP, verdict, event, recovery',meta(left),meta(right))
        if full:
            for a,b in zip(left['timeline'],right['timeline'],strict=True):
                n=b['eye'];assert a['eye']==0,(tag,a['tick'],a['eye'])
                assert {k:q for k,q in a.items() if k not in ('eye','width','runs','gateFill')}=={k:q for k,q in b.items() if k not in ('eye','width','runs','gateFill')},(tag,b['tick'])
                if key=='RN08':
                    assert n==0 and b['gateFill']==0 and a['gateFill']==int(bool(a.get('gate')) and 612<=a['tick']<846),(tag,a['tick'],a['gateFill'])
                    b['beforeGateFill']=a['gateFill']
                elif b['areas']:assert 5<=n<=7,(tag,b['tick'],n)
                else:assert n==0
                if n:newFrames.append(a['tick'])
                peak=max(peak,n)
                if a.get('runs'):b['beforeForeground']=[a['width'],a['runs']]
            timeline[tag]=right['timeline']
            comparisons[tag]=dict(frames=len(right['timeline']),lastTick=right['timeline'][-1]['tick'],markTicks=[min(newFrames),max(newFrames)] if newFrames else [],maxAddedRects=peak,
                                  atImpact=right['impact'],gate=right.get('gate'),summary=meta(right),unchangedExistingDraw=True)
        else:
            impact=right['impact'][0]
            latency.append(dict(card=key,start=x,side=side,reactionTicks=reaction,inputLatencyTicks=delay,firstCue=42 if key=='RN05' else 252,
                            gateCue=612 if key=='RN08' else None,policy=policy,appliedAfterCue=reaction+delay,hpBeforeReturn=[impact['hp1'],impact['hp2']],
                            verdictTick=impact['tick'],safeAt=right.get('safeAt'),found=right.get('found'),
                            authorityTicks=[e[0] for e in right['events'] if e[1].endswith('authority_lethal')]))
    for key in ('RN05','RN08'):
        for policy in (('walk','idle','tracking') if key=='RN05' else ('walk','outside','idle','cross')):
            case(key,480,1,24,30,policy,True)
        for start in (206,480,754):
            for side in (1,2):
                for reaction in (15,24):
                    for delay in (0,15,30):
                        case(key,start,side,reaction,delay,'walk',False)
                        if key=='RN08':case(key,start,side,reaction,delay,'cross',False)
    (OUT/(mode+'.json')).write_text(json.dumps(dict(fullCases=comparisons,latency=latency),ensure_ascii=False,indent=2)+'\n','utf8')
    (OUT/(mode+'-frames.json.gz')).write_bytes(gzip.compress(json.dumps(timeline,separators=(',',':')).encode(),mtime=0))
    if photos:
        keys=[('RN05','walk',t) for t in (0,42,131,132,138)]
        canvas=Image.new('RGB',(660,412),'#202834');d=ImageDraw.Draw(canvas)
        for i,k in enumerate(keys):
            for j,im in enumerate(photos[k]):
                canvas.paste(im,(i*132,20+j*202));d.text((4+i*132,1+j*202),f'{["before","after"][j]}  t{k[2]}',fill='white')
        canvas.save(OUT/'rn05.png')
        canvas=Image.new('RGB',(960,640),'#202834');d=ImageDraw.Draw(canvas)
        for i,(policy,t) in enumerate([('walk',252),('walk',612),('walk',840),('idle',839)]):
            for j,im in enumerate(photos['RN08',policy,t]):
                canvas.paste(im,(j*480,18+i*160));d.text((j*480+6,2+i*160),f'RN08 {policy}, tick {t}, {["before","after"][j]}',fill='white')
        canvas.save(OUT/'rn08.png')
    if args.sheet:
        info=dict(input=args.sheet.name,sha256=hashlib.sha256(args.sheet.read_bytes()).hexdigest())
        (OUT/'sheet.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n','utf8')
    print(mode,[(n,d['frames'],d['maxAddedRects']) for n,d in comparisons.items()],len(latency),flush=True)
if __name__=='__main__':main()
