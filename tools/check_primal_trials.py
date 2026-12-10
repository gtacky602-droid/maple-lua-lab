"""Verify shape, HP, window colors and every input route against the shipped parent."""
import argparse,gzip,hashlib,json
from pathlib import Path
from PIL import Image,ImageDraw

def load(p):
    raw=p.read_bytes();return json.loads(gzip.decompress(raw) if p.suffix=='.gz' else raw)
def write(p,x):
    p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf8')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',type=Path);p.add_argument('parent',type=Path);p.add_argument('evidence',type=Path);a=p.parse_args()
    e=a.evidence;after,old,web=[load(e/(v+'.json.gz')) for v in ['after','before','web']]
    cases={};overlay=Image.new('RGB',(700,600),'#171b24');pen=ImageDraw.Draw(overlay)
    for name,(rows,probes,transition) in after.items():
        gate,cuts,direction=name.split('/');ori='L' if direction=='-1' else 'R'
        assert rows==web[name][0] and probes==web[name][1] and old[name][1:]==[probes,transition]
        assert transition[0][:2]==[gate,'WG15']
        for key in sorted({r[0] for r in rows}):
            before=[r for r in old[name][0] if r[0]==key];now=[r for r in rows if r[0]==key]
            assert len(now)==len(before)
            oldUnder=0;oldMissingTop=0;windows=[]
            for r,b in zip(now,before,strict=True):
                card,t,z,rects,hit,total=r
                assert r[:3]==b[:3] and r[4:]==b[4:]
                if not z:
                    assert not rects and not hit
                    continue
                l,top,right,bottom,at=z
                active=t>=at
                assert bool(hit)==active
                thick=4 if active else 2;color='#ff8d61' if active else '#ffe394'
                assert len(rects)==4 and all(d[4]==color for d in rects)
                expected=[[l,top,right-l,thick],[l,bottom-thick,right-l,thick],[l,top+thick,thick,bottom-top-2*thick],[right-thick,top+thick,thick,bottom-top-2*thick]]
                assert all(abs(u-v)<1e-7 for d,want in zip(rects,expected,strict=True) for u,v in zip(d[:4],want,strict=True))
                if t==at:windows.append(at)
                oldUnder=max(oldUnder,bottom-max(d[1]+d[3] for d in b[3]))
                if not any(abs(d[1]-top)<1e-7 and abs(d[2]-(right-l))<1e-7 for d in b[3]):oldMissingTop+=1
            assert windows==([300,660,960] if key=='WG14' else [180])
            scored=[p for p in probes if p[0]==key]
            assert len(scored)==len(windows)
            damage=26 if key=='WG14' else 78
            for _,t,points in scored:
                assert [p[2] for p in points]==[0,damage,damage,damage,damage,0,0,damage,damage,damage,damage,0]
            cases[f'{key}-{gate}-cut{cuts}-{ori}']={'frames':len(now),'failedTicks':0,'warningStarts':[v-76 for v in windows] if key=='WG14' else [0],'activeStarts':windows,'activeFrames':sum(bool(r[4]) for r in now),'oldMaximumHiddenBottomPx':oldUnder,'oldAbsentFullTopFrames':oldMissingTop,'boundaryHpProbes':len(scored)*12}
            if direction=='-1' and gate=='WG14' and cuts in ['0','3']:
                i=(0 if key=='WG14' else 2)+(cuts=='3');y=i*150
                r=next(r for r in now if r[4]);l,top,right,bottom,at=r[2]
                pen.text((5,y+3),f'{key} cut {cuts} t={at} / cyan = visible edge, yellow = hit probe',fill='white')
                xy=lambda x,f:(20+x*.69,y+29+(f-top)*100/(bottom-top))
                pen.rectangle([xy(l,top),xy(right,bottom)],outline='cyan',width=2)
                for x,py,d in scored[0][2]:
                    xx,yy=xy(x,py);pen.ellipse((xx-2,yy-2,xx+2,yy+2),fill='yellow' if d else 'magenta')
    overlay.save(e/'contact-overlay.png');write(e/'results.json',{'cases':cases})
    image=load(e/'R499/foreground.json');assert len(image)==24
    for r in image:
        assert r['runs']<=5504 and all(n>0 and lost==0 for n,lost in r['actorPixelsAndHidden'])
        assert (r['visibleEffectPixels']>0)==(r['edges']==4)
    inputs=load(a.stage.parent/'evidence/inputs-after.json')
    assert inputs==load(a.stage.parent/'evidence/inputs-before.json')
    assert len(inputs['expiredTrial'])==76 and len(inputs['pillars'])==13
    assert all(bool(r['catastropheDamage'])==(r['policy']!='dodge') for r in inputs['expiredTrial'])
    assert sum(r['result']=='seals_broken' for r in inputs['pillars'])==12
    assert all(not r['damage'] for r in inputs['pillars'] if r['jump_waves'])
    wave=inputs['perWaveReaction']
    assert len(wave)==48
    assert all(r['result']=='WG17' for r in wave if r['turnAndDrop'])
    assert all(r['hpAfter']==r['hpBefore'] for r in wave if r['turnAndDrop'] and r['jumpWaves'])
    assert all(r['result']=='WG15' for r in wave if not r['turnAndDrop'] and r['cuts']==3)
    (e/'inputs.json.gz').write_bytes(gzip.compress(json.dumps(inputs,separators=(',',':')).encode(),mtime=0))
    receipt=load(a.stage.parent/'evidence'/f'{a.stage.stem}-build.json')
    assert receipt['sha256']==hashlib.sha256(a.stage.read_bytes()).hexdigest() and receipt['baseSha256']==hashlib.sha256(a.parent.read_bytes()).hexdigest()
    assert receipt['loadTier']=='high' and receipt['readbackScripts']==57 and receipt['changedScripts']==['MapleLogic011']
    reg=a.stage.parent/'evidence'/a.stage.stem
    reports={k:load(reg/f'{k}-regression/summary.json') for k in ['field','weekly']}
    assert all(x['status']=='passed' for g in reports.values() for x in g.values())
    reports['ordinary']=load(reg/'ordinary-regression.json')
    assert (len(reports['field']),len(reports['weekly']),reports['ordinary']['matchingFrames'])==(50,16,175) and not reports['ordinary']['differences']
    write(e/'regressions.json',reports)
    write(e/'stage.json',{'build':{k:v for k,v in receipt.items() if k!='scriptHashes'},'geometry':{'cases':len(cases),'frames':sum(x['frames'] for x in cases.values()),'failedFrames':0},'inputRoutes':137,'foregrounds':24})
if __name__=='__main__':main()
