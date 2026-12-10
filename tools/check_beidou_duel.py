"""Fail on a missing pixel edge, wrongly colored tick, altered contact, or hidden actor pixel."""
import argparse,gzip,json
from pathlib import Path
from PIL import Image,ImageDraw
E=Path(__file__).resolve().parents[1]/'evidence/boss-geometry/beidou-duel'

def load(name):
    return json.loads(gzip.decompress((E/(name+'.json.gz')).read_bytes()))

def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')

def main(stage):
    current=load('geometry-packed-after')
    assert current==load('geometry-web')
    prior=load('geometry-packed-before')
    routes=load('native-after')
    before=load('native-before')
    assert routes==load('input-after') and before==load('input-before')
    assert len(current)==44 and len(routes)==1100
    cases={};overlay=Image.new('RGB',(550,180*5),'#171821')
    draw=ImageDraw.Draw(overlay)
    for name,rows in current.items():
        mode,key,direction,edge=name.split('/')
        attack={'wakeBait':'wake','wakeOver':'wake','feint':'overhead'}.get(key,key)
        first=next(r[0] for r in rows if r[12])
        old=prior[name]
        active=[r for r in rows if r[12]]
        assert len(active)==6 and sum(r[12] for r in old)==6
        assert [r[13] for r in old if r[12]]==[r[13] for r in active]
        for r in rows:
            t,phase,tick,span,keyAt,lo,hi,top,bottom,ink,hue,bounds,damage,points=r
            is_hit=phase=='strike' and 7<=tick<13
            color=('#b298be' if phase=='feint' else '#dfb6ff' if is_hit else '' if phase=='strike' and tick>=13 else '#f68f81')
            assert damage==is_hit and hue==color and bool(ink)==bool(color),(name,r)
            if color:assert bounds==[lo,top,hi,bottom],(name,r)
            if damage:assert points==[0,1,1,1,0,0,0,1,1],(name,r)
        cases['-'.join([attack,mode,key,'L' if direction=='-1' else 'R',edge])]={'frames':len(rows),'failedTicks':0,'firstDamageTick':first,'firstDamageAfterFeintLock':first-(31 if key=='feint' else 0),'oldFalseActiveFrames':sum(r[10]=='#dfb6ff' and not r[12] for r in old)}
        if mode=='extreme' and direction=='1' and edge=='0' and key in ['baited','quiet','overhead','sweep','wakeBait']:
            pos=['baited','quiet','overhead','sweep','wakeBait'].index(key)*180
            r=active[0];x,y,xx,yy=r[11];scale=.9
            xy=lambda a,b:(24+scale*(a-x),pos+23+scale*(b-y))
            draw.text((4,pos+3),f'{attack}: tick {first}; cyan=effect bounds / yellow=contact probes',fill='white')
            draw.rectangle([xy(x,y),xy(xx,yy)],outline='cyan',width=2)
            for px,py,hit in [(x-1,yy,0),(x,yy,1),((x+xx)/2,yy,1),(xx,yy,1),(xx+1,yy,0),(x,y-1,0),(x,y,0),(x,y+.01,1)]:
                ax,ay=xy(px,py); draw.ellipse((ax-2,ay-2,ax+2,ay+2),fill='yellow' if hit else 'magenta')
    overlay.save(E/'contact-overlay.png')
    for r,old in zip(routes,before,strict=True):
        assert r[:7]==old[:7]
        if r[6]=='idle':
            assert r[10]==[[r[7],r[8]-r[9]]] and r[8]-r[9]==old[8]-old[9]>0
        elif r[6] in ('walkJump','dodge'):
            assert r[8]==r[9],r
    foreground=json.loads((E/'R493/foreground.json').read_bytes())
    for key,v in foreground.items():
        assert v['width']==640 and v['runs']<=5504
        assert (v['changedImagePixels']>0)==(not key.endswith('strike/13'))
        assert all(ink>0 and lost==0 for ink,lost in v['actorSpriteCorePixelsAndHidden'])
    save(E/'results.json',{'cases':cases})
    receipt=json.loads((stage.parent/'evidence'/f'{stage.stem}-build.json').read_bytes())
    import hashlib
    assert hashlib.sha256(stage.read_bytes()).hexdigest()==receipt['sha256']
    assert receipt['loadTier']=='high' and receipt['readbackScripts']==57
    save(E/'stage.json',{'build':{k:v for k,v in receipt.items() if k!='scriptHashes'},'geometry':{'cases':len(cases),'frames':sum(len(v) for v in current.values()),'failedFrames':0},'inputs':len(routes),'fittedForegrounds':len(foreground),'changedActorPixels':0})

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',type=Path)
    main(p.parse_args().stage)

