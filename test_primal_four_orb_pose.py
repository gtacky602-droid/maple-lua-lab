"""Replay all four WG01 orbs through the standard GIL compositor."""
import argparse
import hashlib
import json
import tempfile
import numpy as np
from pathlib import Path
from PIL import Image,ImageDraw
from runtime import native
from experience import LEVELS

BODY_SOURCE="gosoythoth-idle-source-v1.png"
from test_weekly_composed_tiles import instrument,pixels

CLASSIFY="""function(f)
 local rest,wings={},{{},{}}
 local tones={['#321b3f']=1,['#b94a38']=1,['#ffad56']=1,['#ffebaf']=1,
              ['#28234f']=2,['#594eb5']=2,['#a991ff']=2,['#d9ecff']=2}
 for i,d in ipairs(f.draws) do
  if i<=100 and tones[d.color] then local g=wings[tones[d.color]];g[#g+1]={d.x,d.y,d.w,d.h,d.color}
  else rest[#rest+1]=d end
 end
 return rest,wings end"""
def replay(gil,folder,board,row,key='WG01',inside=False):
    four=key=='WG01'
    samples=(60,72,81,102) if four else (54,96,108,119)
    gap_ticks=(*samples,132,141,162,171) if four else (*samples,32,73,129,168)
    duration=330 if four else 270
    ctx,lua,tmp=instrument(gil,folder);C=ctx.C
    s=C.new(12);C.action(s,'story_start')
    C.grantExp(s,LEVELS[103]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'natlan-hub');C.enterStoryNode(s,'primal-fire-sundered-forge')
    s.actors[2].hp=0;actor=s.actors[1];actor.x,actor.y,actor.ground=480,480,True
    w,spec=C.currentWeeklyBoss(s);w.index=list(spec.first.values()).index(key)+1
    w.cast,w.rest=None,0
    metric={'hp':[],'minWidth':640,'worst640':[0,0],'partCounts':[], 'snapshot':{}}
    trace=hashlib.sha256();empty=lua.table();groups=lua.eval(CLASSIFY)
    for tick in range(duration):
        C.step(s,1/60,empty);c=w.cast
        if not c:break
        assert c.key==key
        t=c.t;frame=C.frame(s,'sprite','h64c32');rest,wings=groups(frame)
        if inside and t==54:
            z=frame.weeklyBoss.primal.warnings[1];assert z
            actor.x=(z.lo+z.hi)/2;actor.y=spec.floorY;actor.vy=0;actor.ground=True;actor.inv=0
        counts=[len(wings[i]) for i in [1,2]]
        if counts not in metric['partCounts']:metric['partCounts'].append(counts)
        assert min(counts)>40,counts
        trace.update(json.dumps([t,actor.hp,w.primary.hp,spec.floorY,native(rest),native(frame.weeklyBoss.primal)],sort_keys=True,separators=(',',':')).encode())
        if not metric['hp'] or metric['hp'][-1][1]!=actor.hp:metric['hp'].append([t,actor.hp])
        fitted,width=ctx.fitForeground(frame,5504);metric['minWidth']=min(width,metric['minWidth'])
        n=len(fitted) if width==640 else len(ctx.raster(frame,640,360))
        if n>metric['worst640'][1]:metric['worst640']=[t,n]
        if t in gap_ticks:
            layer=lua.table();layer.draws=lua.table_from([d for d in frame.draws.values() if d.source==BODY_SOURCE])
            assert len(layer.draws)==1
            body=np.any(np.asarray(pixels(ctx.raster(layer,640,360),640))!=0,axis=2)
            gaps=[]
            for side,wing in enumerate(wings.values()):
                edge=[]
                for r in wing.values():
                    left=round(r[1]*2/3);right=round((r[1]+r[3])*2/3)
                    for y in range(max(0,round(r[2]*2/3)),min(360,round((r[2]+r[4])*2/3))):
                        cols=np.flatnonzero(body[y])
                        if len(cols):edge.append(int(cols[0]-right if side==0 else left-cols[-1]-1))
                assert edge and min(edge)>0,(t,side,min(edge))
                gaps.append(min(edge))
            metric.setdefault('minimumHorizontalGapAt640',{})[t]=gaps
        if t in samples:
            k=samples.index(t);x=k*320;y=row*204
            board.paste(pixels(fitted,width).resize((320,180),Image.Resampling.NEAREST),(x,y+22))
            ImageDraw.Draw(board).text((x+4,y+3),f'{[gil.stem,key][row]} / {t} / width {width}')
            metric['snapshot'][t]=[[min(v[1] for v in g.values()),min(v[2] for v in g.values()),
              max(v[1]+v[3] for v in g.values()),max(v[2]+v[4] for v in g.values())] for g in wings.values()]
    metric['last']=t;metric['nonWingTrace']=trace.hexdigest()
    assert t==duration-1
    return metric
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('gil',type=Path);p.add_argument('patched',type=Path);p.add_argument('out',type=Path);p.add_argument('--inside',action='store_true');p.add_argument('--move',choices=['WG01','WG02'],default='WG01');a=p.parse_args()
    board=Image.new('RGB',(1280,408));report={'stageSHA256':hashlib.sha256(a.gil.read_bytes()).hexdigest()}
    with tempfile.TemporaryDirectory() as folder:
        directory=Path(folder);(directory/'MapleView.lua').write_bytes((a.patched/'MapleView.lua').read_bytes())
        for row,(name,src) in enumerate((('original',directory),('candidate',a.patched))):
            report[name]=replay(a.gil,src,board,row,a.move,a.inside);print(name,report[name]['worst640'],flush=True)
    assert report['original']['nonWingTrace']==report['candidate']['nonWingTrace']
    if a.inside:assert len(report['candidate']['hp'])>1 and report['candidate']['hp'][1][0]==108
    assert report['original']['snapshot']!=report['candidate']['snapshot']
    a.out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    board.save(a.out.with_suffix('.png'))
