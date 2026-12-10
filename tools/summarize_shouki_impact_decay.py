"""Check artist-sheet fragments against control frames, suppressions and actual cast contacts."""
import gzip
import json
import sys
from pathlib import Path
from PIL import Image,ImageDraw

def read(p):
    return json.loads(p.read_bytes())

def summarize(root,out):
    out.mkdir(parents=True,exist_ok=True)
    stages={}
    for prefix in ('','thunder-'):
        rows=[read(root/(prefix+k)/'samples.json') for k in ('before','after')]
        assert len(rows[0])==len(rows[1])==(2000 if prefix else 800)
        old,new=rows
        fields=['dir','element','t','center','floor','hp','arms','warning']
        assert all(all(a[k]==b[k] for k in fields) for a,b in zip(old,new))
        assert max(r['rects'] for r in new)<=5504
        if not prefix: assert not any(r['ink'] for r in old)
        variants=('normal','left','right','both','restart') if prefix else ('pyro','cryo')
        windows=[(72,78),(120,126),(168,174)] if prefix else [(90,102),(168,180)]
        measured=[]
        for variant in variants:
            for side in (-1,1):
                pair=[r for r in new if r['dir']==side and r['variant']==variant]
                for i,(first,end) in enumerate(windows):
                    suppress=bool(prefix) and i<2 and variant in ('both',('left','right')[i])
                    active=first
                    if prefix and i==0 and variant=='restart':
                        active=next(r['t'] for r in pair if any(h[-1]<=r['t'] and h[0]<=240<=h[1] for h in r['warning']))
                    groups=[('active',active,end),('decay',end,end+12)]
                    if prefix:groups.insert(0,('tell',active-12,active))
                    for phase,start,stop in groups:
                        values=[r['ink'] for r in pair if start<=r['t']<stop]
                        assert len(values)==stop-start
                        if suppress:assert max(values)==0,(variant,side,i,phase,values)
                        else:assert min(values)>0,(variant,side,i,phase,values)
                        measured.append([variant,side,i+1,phase,start,stop-1,min(values),max(values)])
                    assert pair[end+12-1]['ink']==0,(variant,i,side)
        label='WN02' if prefix else 'WN01'
        stages[label]=dict(pairs=len(new),unchanged=fields,measurements=measured,
            profiles={k:dict(minWidth=min(r['width'] for r in rr),maxRects=max(r['rects'] for r in rr)) for k,rr in zip(('R514','R515'),rows)})
        for k in ('before','after'):
            path=root/(prefix+k)/'samples.json'
            (out/(prefix+k+'.json.gz')).write_bytes(gzip.compress(path.read_bytes(),mtime=0))
        for variant in (['normal'] if prefix else variants):
            times=[156,168,174,179,185] if prefix else [167,168,180,185,191]
            center=480 if prefix else 635
            sheet=Image.new('RGB',(5*216,2*125),'#24283a')
            for j,k in enumerate(('before','after')):
                for i,t in enumerate(times):
                    im=Image.open(root/(prefix+k)/f'1_{variant}_{t}.png').convert('RGBA')
                    tile=im.crop((center-108,375,center+108,483))
                    sheet.paste(tile,(i*216,j*125+17),tile)
                    ImageDraw.Draw(sheet).text((i*216+3,j*125+1),f'{label}/{variant} R{514+j} t{t}',fill='white')
            sheet.save(out/f'{label}-{variant}.png')
    geom={}
    for channel in ('web','packed'):
        arms=read(root/(channel+'-arm-geometry')/'results.json')['cases']
        hands=read(root/(channel+'-hands')/'hands.json')['cases']
        wanted={k:v for k,v in {**arms,**hands}.items() if k.startswith(('WN01','WN02'))}
        assert len(wanted)==16 and all(not v['failedTicks'] and not v.get('unreadableTicks') for v in wanted.values())
        geom[channel]={k:{key:v[key] for key in ('ticks','hits','maxFinalError','maxVisibleExtentError') if key in v} for k,v in wanted.items()}
    rb=root/'evidence/MAPLE_R515'
    for group,n in [('field',50),('weekly',16)]:
        tests=read(rb/(group+'-regression')/'summary.json')
        assert len(tests)==n and all(v['status']=='passed' for v in tests.values())
    ordinary=read(rb/'ordinary-regression.json')
    assert ordinary['matchingFrames']==175 and not ordinary['differences']
    build=read(root/'evidence/MAPLE_R515-build.json')
    receipt=dict(sha256=build['sha256'],parent=build['baseSha256'],scripts=build['readbackScripts'],changed=build['changedScripts'],loadTier=build['loadTier'],regression=[50,16,175],measurementColumns=['variant','direction','strike','phase','first','last','minVisiblePixels','maxVisiblePixels'],stages=stages,geometry=geom,rawDirectory=str(root),nativeGameSolo=False)
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':
    summarize(*(Path(x) for x in sys.argv[1:]))
