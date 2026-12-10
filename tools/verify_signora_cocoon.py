"""Verify both readbacks, the fixed combat controls and the per-tick native/Web measurements."""
import argparse
import gzip
import hashlib
import json
import shutil
from pathlib import Path


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(parent, root, out):
    out.mkdir(parents=True,exist_ok=True)
    evidence = root/'evidence'
    stage = load(evidence/'MAPLE_R489-build.json')
    previous = load(parent/'evidence/MAPLE_R488-build.json')
    assert digest(root/'MAPLE_R489.gil') == stage['sha256'] == load(evidence/'container.json')['sha256']
    assert load(evidence/'container.json')['valid'] and stage['loadTier']=='high'
    assert digest(parent/'MAPLE_R488.gil') == previous['sha256'] == stage['baseSha256']
    assert len(stage['scriptHashes']) == len(previous['scriptHashes']) == 57
    assert [k for k,v in stage['scriptHashes'].items() if v!=previous['scriptHashes'][k]]==['MapleLogic010']
    for name,sha in stage['scriptHashes'].items():
        assert digest(root/'work/MAPLE_R489/work/readback'/(name+'.lua'))==sha
    before,after=[load(root/k/'results.json') for k in ('r488','r489')]
    assert before == load(root/'before-web/results.json')
    assert after == load(root/'candidate-web/results.json')
    assert before['cases'].keys()==after['cases'].keys()
    for result,first,damaged in [(before,240,2),(after,228,0)]:
        for side in ('L','R'):
            row=result['cases']['WS08-'+side]
            assert row['warningToFirstHitTicks']==300-first
            assert result['contacts'][side]['active']==[[300,305]]
            assert row['hpStart']-row['hpEnd']==8 and row['frames']==311
            for t,center,color in result['contacts'][side]['trackingAndSecondPulse']:
                phase=t%360
                assert (center is not None)==(first<=phase<=305), (side,t,center)
                if center is not None:
                    expected='active' if first==228 and phase>=300 else 'warning'
                    assert color==expected, (side,t,color)
        routes=result['routes']
        assert len(routes)==42
        assert sum(bool(r['hits']) for r in routes if r['reaction']>=0)==damaged
        assert all(r['hits'] for r in routes if r['reaction']<0)
    for side in ('L','R'):
        assert before['contacts'][side]['edgeHpLoss']==after['contacts'][side]['edgeHpLoss']
        assert before['cases']['WS08-'+side]['maxMissingUsingEitherColor']==5766
        assert before['cases']['WS08-'+side]['missingActivePixels']==[[t,6138] for t in range(300,306)]
        assert after['cases']['WS08-'+side]['warning']==[[228,299]]
        assert after['cases']['WS08-'+side]['activeDraw']==[[300,305]]
    assert all(not c['failedTicks'] for c in after['cases'].values())
    for rev in ('r488','r489'):
        raw=root/rev
        for name,case in load(raw/'results.json')['cases'].items():
            path=raw/(name+'.json.gz')
            assert hashlib.sha256(gzip.decompress(path.read_bytes())).hexdigest()==case['traceSha256']
            dest=out/rev;dest.mkdir(exist_ok=True)
            shutil.copyfile(path,dest/path.name)
        shutil.copyfile(raw/'results.json',out/(rev+'-measurements.json'))
        shutil.copyfile(raw/'WS08-L-f300.png',out/(rev+'-pressure-overlay.png'))
    raster=load(root/'foreground/foreground.json')
    assert raster['maxOuterErrorPhysicalPx']<=1 and raster['framesPerStage']==160
    all_runs=[row for group in raster['traces'].values() for rows in group.values() for row in rows]
    assert max(r['runs'] for r in all_runs)<=5504
    shutil.copyfile(root/'foreground/comparison.png',out/'foreground.png')
    shutil.copyfile(root/'foreground/foreground.json',out/'foreground.json')
    regressions={}
    for name,count in [('field',50),('weekly',16)]:
        path=evidence/'MAPLE_R489'/(name+'-regression')/'summary.json'
        summary=load(path)
        assert len(summary)==count and all(r['status']=='passed' for r in summary.values())
        regressions[name]=dict(passed=count,sha256=digest(path))
    ordinary=load(evidence/'MAPLE_R489/ordinary-regression.json')
    assert ordinary['matchingFrames']==175 and not ordinary['differences'] and len(ordinary['areas'])==7
    regressions['ordinary']={k:ordinary[k] for k in ('matchingFrames','areas','basis')}
    # WS08 is the seal's pressure object, separate from the 297 move-table entries.
    roster={k:v for k,v in after['cases'].items() if not k.startswith('WS08-')}
    (out/'results.json').write_text(json.dumps({'cases':roster},indent=2)+'\n',encoding='utf8')
    stage.pop('scriptHashes')
    stage.update(geometry=dict(cases=len(roster),failedFrames=0,pressureCases=2,frames=sum(c['frames'] for c in after['cases'].values())),
                 regressions=regressions,nativeSoloVerified=False)
    (out/'stage.json').write_text(json.dumps(stage,indent=2)+'\n',encoding='utf8')
    print(stage['sha256'],stage['geometry'],regressions['ordinary']['matchingFrames'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('parent','root','out'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    verify(a.parent,a.root,a.out)
