"""Check foreground visibility against a read-back R513 control and write a compact receipt."""
import json
import sys
from pathlib import Path
from PIL import Image,ImageDraw
from audit_packed_roar import load_engine,check

def load(path):
    return json.loads(path.read_bytes())

def summarize(base,root,out):
    before,after=(load(root/k/'samples.json') for k in ['before','after'])
    assert len(before)==len(after)==384
    fields=('dir','t','origin','camera','heroHP','allyHP','bossHP')
    assert all(tuple(a[k] for k in fields)==tuple(b[k] for k in fields) for a,b in zip(before,after))
    waves=[]
    for direction in (-1,1):
        for start in (108,138,168):
            rows=[r for r in after if r['dir']==direction and start<=r['t']<start+12]
            old=[r for r in before if r['dir']==direction and start<=r['t']<start+12]
            assert len(rows)==len(old)==12
            assert all(r['ink']==[0,0,0] for r in old)
            minima=[min(r['ink'][zone] for r in rows) for zone in range(3)]
            assert min(minima)>0
            waves.append(dict(direction=direction,start=start,end=start+11,minVisibleRasterPixelsLeftMiddleRight=minima))
    geom={}
    for key in ('web','packed'):
        casts=load(root/(key+'-geometry')/'results.json')['casts']
        for row in casts:
            assert row['frames_checked']==252
            assert all(f['invisible_area_px']==f['visual_only_area_px']==0 for f in row['active_frames'])
        geom[key]=[{k:r[k] for k in ('facing','frames_checked','hit_periods')} for r in casts]
    package=load(root/'evidence/MAPLE_R514-build.json')
    read=root/'work/MAPLE_R514/work/readback'
    hp=check(*load_engine(base,base))
    assert hp==check(*load_engine(read,read))
    regress={}
    for group,expected in [('field',50),('weekly',16)]:
        result=load(root/'evidence/MAPLE_R514'/(group+'-regression')/'summary.json')
        assert len(result)==expected and all(v['status']=='passed' for v in result.values())
        regress[group]=len(result)
    ordinary=load(root/'evidence/MAPLE_R514/ordinary-regression.json')
    assert ordinary['matchingFrames']==175 and not ordinary['differences']
    regress['ordinary']=175
    out.mkdir(parents=True,exist_ok=True)
    for d in (-1,1):
        sheet=Image.new('RGB',(3*300,2*104),'#24283a')
        for i,t in enumerate((114,144,174)):
            for j,k in enumerate(('before','after')):
                frame=Image.open(root/k/f'{d}_{t}.png').convert('RGBA').crop((300,380,660,484)).resize((300,86),Image.Resampling.NEAREST)
                sheet.paste(frame,(i*300,104*j+16),frame)
                ImageDraw.Draw(sheet).text((i*300+6,104*j+1),f'R{513+j} / WA10 / {t}',fill='white')
        sheet.save(out/f'comparison-{d}.png')
    result=dict(stage=package['stage'],sha256=package['sha256'],baseSha256=package['baseSha256'],loadTier=package['loadTier'],scripts=package['readbackScripts'],changed=package['changedScripts'],regression=regress,geometry=geom,waves=waves,stationaryDamageCases=hp,rawEvidenceDirectory=str(root),realGameVerified=False,
        frameComparison=dict(pairedFrames=384,identicalFields=fields,profiles={k:dict(maxRects=max(r['rectangles'] for r in rr),minWidth=min(r['width'] for r in rr),maxWidth=max(r['width'] for r in rr)) for k,rr in [('R513',before),('R514',after)]}),
        inputSheetSHA256='f854e1ebbbabfef80d72e4880d3d0bc0f7ee6b64b6da88f64f9f8cf9390640a3')
    (out/'receipt.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':
    summarize(*(Path(x) for x in sys.argv[1:]))
