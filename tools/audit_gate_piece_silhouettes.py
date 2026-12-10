"""Compare complete Web or packaged gate casts with the same real move controller."""
import argparse,gzip,json,subprocess,tempfile,shutil
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
import audit_boss_reaction_routes as eng
from audit_gate_king_steps import setup
from runtime import native,runtime
from test_weekly_composed_tiles import instrument,pixels

ROOT=eng.ROOT
OUT=ROOT/'evidence/gate-moving-pieces'
TIMES={'WT01':(50,60,72,84,119,132,143,190,204,219),'WT02':(92,155,236,252,285,300),'WT03':(72,122,130,146)}
PICK="""function(f)
 local out={}
 for _,d in ipairs(f.draws) do
  out[#out+1]=table.concat({d.kind,d.x or 0,d.y or 0,d.w or 0,d.h or 0,d.color or '',d.opacity or 1,d.text or '',d.rotation or 0,d.source or '', d.flip and 1 or 0},'|')
 end
 return table.concat(out,'\\n')
end"""

def load_stage(stage):
    if stage is None:return (*runtime(),None,None)
    temp=tempfile.TemporaryDirectory();path=Path(temp.name)
    shutil.copyfile(stage.parent/'work'/stage.stem/'work/readback/MapleView.lua',path/'MapleView.lua')
    ctx,lua,host=instrument(stage,path)
    return lua,ctx.C,ctx,(temp,host)

def start(env,key,x):
    lua,core,ctx,_=env;eng.C=core;eng.L=lua;eng.empty=lua.table()
    if key!='WT03':s,w,spec,a=setup(x,key)
    else:
        s=core.new(12);core.action(s,'story_start');core.grantExp(s,eng.LEVELS[111]['maple_reference_total_exp_to_reach'],'quest')
        core.enterStoryNode(s,'mond-town');core.enterStoryNode(s,'mond-gate-chess-court')
        w,spec=core.currentWeeklyBoss(s);a=s.actors[1];s.actors[2].hp=0
        a.x,a.y,a.vy,a.ground=x,spec.floorY,0,True
        w.rest=0
        for _ in range(100):
            if w.cast:break
            eng.step(s)
    assert w.cast.key==key
    return s,w,spec,a

def diagram(f):
    im=Image.new('RGB',(960,540),'#242437');p=ImageDraw.Draw(im)
    for d in f.draws.values():
        if d.kind=='rect' and d.w>=.1 and d.h>=.1:
            x,y=round(d.x),round(d.y);r,b=round(d.x+d.w),round(d.y+d.h)
            if r>x and b>y:p.rectangle((x,y,r-1,b-1),fill=d.color)
    return im

def compare(key,x,envs,summary,flow,photos):
    # Leave all authoritative movement, floor contacts, shot life and damage intact.
    parties=[start(env,key,x) for env in envs]
    probes=[env[0].execute((ROOT/'tools/probe_gate_steps.lua').read_text('utf8'))(env[1],key)[0] for env in envs]
    render=[e[0].eval(PICK) for e in envs]
    cast=parties[0][1].cast;duration=cast.move.total or 240
    sizes=[];damageFrames=0
    for t in range(duration):
        pair=[]
        for i,((lua,C,ctx,_),(s,w,sp,a)) in enumerate(zip(envs,parties)):
            if t:C.step(s,1/60,lua.table())
            c=w.cast
            f=C.frame(s,'sprite','h64c32')
            truth=native(probes[i]())
            shots=[[p.x,p.y,p.dx] for p in c.shots.values()] if c else []
            state=dict(pos=[w.king.x,w.king.y,w.king.dir],actor=[a.x,a.y,a.hp],floor=sp.floorY,
                       card=c and c.key,points=native(c.points) if c else [],shots=shots,damage=truth,
                       gate=native(f.weeklyBoss.gate))
            pair.append((state,render[i](f).splitlines(),f))
        old,new=pair
        assert old[0]==new[0],(key,x,t,'state, floor warning or damage changed')
        damageFrames+=bool(old[0]['damage'])
        # Original draw commands must be an exact ordered subsequence.
        baseline,after=old[1],new[1];i=0;added=[]
        for cmd in after:
            if i<len(baseline) and cmd==baseline[i]:i+=1
            else:added.append(cmd)
        assert i==len(baseline),(key,x,t,'base drawing changed')
        assert all(d.startswith('rect|') for d in added)
        if added and key=='WT01':
            base=next(d for d in pair[0][2].draws.values() if d.color=='#542438' and d.w==88 and d.h==9)
            assert all(float(v[2])+float(v[4])<=base.y+9+.001 for v in (d.split('|') for d in added))
        sizes.append(len(added))
        sample=dict(t=t,king=old[0]['pos'],damage=old[0]['damage'],actor=old[0]['actor'],added=len(added),warnings=old[0]['gate']['warnings'])
        if t in TIMES[key] and x==650:
            # Review from the same cell and tick; the strip is original -> candidate.
            pics=[]
            for j,(env,item) in enumerate(zip(envs,pair)):
                ctx=env[2]
                if ctx is None:
                    s,w,_,_=parties[j]
                    img=diagram(env[1].frame(s,'rect','h48c32'))
                else:
                    runs,width=ctx.fitForeground(item[2],5504)
                    assert len(runs)<=5504
                    sample[['baseForeground','newForeground'][j]]=[width,len(runs)]
                    img=pixels(runs,width).resize((960,540),Image.Resampling.NEAREST)
                if added:
                    rects=[d.split('|') for d in added];cx=sum(float(d[1])+float(d[3])/2 for d in rects)/len(rects)
                else:cx=old[0]['pos'][0]
                cx=int(min(843,max(117,cx)))
                pics.append(img.crop((cx-117,325,cx+117,496)))
            photos.append((key,t,pics))
        flow.append(sample)
    summary.update(frames=duration,existingCommandsChanged=0,gameplayMismatches=0,damageFrames=damageFrames,extraRectsMax=max(sizes),extraRectsMin=min(sizes))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--old',type=Path);p.add_argument('--new',type=Path);a=p.parse_args()
    assert bool(a.old)==bool(a.new)
    if a.old:envs=[load_stage(a.old),load_stage(a.new)]
    else:
        base=subprocess.check_output(['git','show','5ddedfcf:weekly-gate.lua'],cwd=ROOT).decode()
        original=Path.read_text
        with patch.object(Path,'read_text',lambda self,*aa,**kk: base if self==ROOT/'weekly-gate.lua' else original(self,*aa,**kk)):
            before=load_stage(None)
        envs=[before,load_stage(None)]
    prefix='packed' if a.old else 'web';OUT.mkdir(exist_ok=True,parents=True)
    summary={};trace={};photos=[]
    for key in TIMES:
        for x in (100,650):
            name=key+'-'+str(x);summary[name]={};trace[name]=[]
            compare(key,x,envs,summary[name],trace[name],photos)
    # Separate paired strips for the three moves.
    for key in TIMES:
        rows=[p for p in photos if p[0]==key]
        im=Image.new('RGB',(2*234,len(rows)*188),'#242437');d=ImageDraw.Draw(im)
        for i,(_,t,pair) in enumerate(rows):
            for j,img in enumerate(pair):im.paste(img,(j*234,i*188+17))
            d.text((5,i*188+1),f'{key}  {t:03}    previous',fill='white');d.text((240,i*188+1),'candidate',fill='white')
        im.save(OUT/f'{prefix}-{key}.png')
    (OUT/f'{prefix}.json').write_text(json.dumps(summary,indent=2)+'\n','utf8')
    (OUT/f'{prefix}-frames.json.gz').write_bytes(gzip.compress(json.dumps(trace,separators=(',',':')).encode(),mtime=0));print(summary)
if __name__=='__main__':main()
