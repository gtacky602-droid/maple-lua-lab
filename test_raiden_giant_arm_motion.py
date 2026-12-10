"""Compare armored Raiden poses in Web Lua and the R452 readback."""
import argparse
import hashlib
import json
from pathlib import Path

from runtime import ROOT, native, runtime
from experience import LEVELS
from test_coop_local import expand_rectangles
from tools.staged_weekly_test_support import staged_runtime
from test_weekly_composed_tiles import instrument,frame_report
from PIL import Image,ImageDraw


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()


def setup_cast(lua,C,key):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[47]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'inazuma-town')
    C.enterStoryNode(s,'raiden-thunder-echo-arena')
    w,spec=C.currentWeeklyBoss(s)
    w.omen=spec.omen.max
    for _ in range(spec.moves.WR09.total+1): C.step(s,1/60,lua.table())
    assert w.stage=='armored'
    w.armor=spec.armor.max
    s.actors[2].hp=0
    a=s.actors[1]
    a.x,a.y,a.ground,a.inv=420,480,True,0
    w.rest=0
    w.armorIndex=list(spec.armorOrder.values()).index('WR10')+1
    C.step(s,1/60,lua.table())
    c=w.cast
    assert c.id=='WR10'
    c.id,c.key,c.move=key[:4],key,spec.moves[key]
    if key=='WR15': c.location,c.charges=440,0
    return s,w,spec,c,a


def collect(lua,C,key,record_counts,ctx=None,canvas=None):
    s,w,spec,c,a=setup_cast(lua,C,key)
    windows=native(c.move.windows)
    ticks={1,*[t for first,last in windows for t in (first-9,first,last-1,last+13)]}
    rows=[]
    for tick in sorted(ticks):
        while c.t<tick: C.step(s,1/60,lua.table())
        frame=C.frame(s,'sprite','legacy')
        body,rest=[],[]
        for d in native(frame.draws):
            (body if d.get('source')=='raiden-boss-idle-source-v1.png' else rest).append(d)
        assert body, (key,tick)
        row={'tick':tick,'hp':a.hp,'bossHP':w.primary.hp,'floor':spec.floorY,
             'windows':windows,'rest':digest(rest),'pieces':len(body),'body':digest(body)}
        if len(body)>1:
            row['descriptors']=digest([[round(d[k],4) for k in ('x','y','w','h')] + d['box'] for d in body])
            assert max(d['y'] for d in body)<=spec.floorY+0.01
        if record_counts and tick==windows[0][0]:
            for profile in ('h48c32','h32c16'):
                s.packRectArt=False
                draws=native(C.frame(s,'rect',profile).draws)
                s.packRectArt=True
                packed=C.frame(s,'rect',profile)
                pkt={'draws':native(packed.draws),'rectBatches':native(packed.rectBatches)}
                assert list(expand_rectangles(pkt))==draws
                row[profile]=[len(draws),len(pkt['draws'])]
            s.packRectArt=False
            if ctx is not None:
                composed,images=frame_report(ctx,lua,s,key,tick)
                row['composed']=composed
                index=['WR10','WR11','WR11.sweep','WR13','WR15'].index(key)
                canvas.paste(images[1].resize((320,180),Image.Resampling.NEAREST),((index%3)*320,(index//3)*205+22))
                ImageDraw.Draw(canvas).text(((index%3)*320+4,(index//3)*205+4),f'{key} / tick {tick}')
        rows.append(row)
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('baseline',type=Path)
    p.add_argument('patched',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    results={}
    canvas=Image.new('RGB',(960,410))
    for label in ('web','baseline','nativeCandidate'):
        if label=='web':lua,C=runtime()
        elif label=='nativeCandidate':
            ctx,lua,tmp=instrument(args.baseline.resolve(),args.patched.resolve());C=ctx.C
        else:
            ctx,lua=staged_runtime(args.baseline.resolve(),args.patched.resolve() if label=='nativeCandidate' else None,
                                   ('MapleLogic005','MapleLogic010'))
            C=ctx.C
        results[label]={key:collect(lua,C,key,True,ctx if label=='nativeCandidate' else None,canvas) for key in ('WR10','WR11','WR11.sweep','WR13','WR15')}
    for key,rows in results['baseline'].items():
        for base,after,web in zip(rows,results['nativeCandidate'][key],results['web'][key],strict=True):
            for field in ('tick','hp','bossHP','floor','windows','rest'):
                assert base[field]==after[field],(key,field,base,after)
            if 'descriptors' in after:
                assert after['descriptors']==web['descriptors'],(key,after['tick'],after,web)
    results['baselineGilSha256']=hashlib.sha256(args.baseline.read_bytes()).hexdigest()
    args.output.write_text(json.dumps(results,indent=2)+'\n',encoding='utf8')
    canvas.save(args.output.with_suffix('.png'))
