"""Play 1,100 normal ticks twice through the authentic R450 Lua compositor."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
from measure_canopy_native_cleanup import startup,to_image
from canopy_protected_cleanup import locked_mask
from audit_boss_raster import compare,profiles,render,runs

COUNT=1100
LIMIT=5504
POSES=['idle','sporeWarning','sporeRelease','jump','landing','recover']
def snapshot(ctx,s):
    f=ctx.C.frame(s,'sprite','h64c32')
    result,width=ctx.fitForeground(f,LIMIT)
    fixed=result if width==640 else ctx.raster(f,640,360)
    return f,result,width,fixed
def checksum_image(runs,width):
    image=to_image(runs,width)
    return sha256(image.tobytes()).hexdigest()
def controls(gil,patch):
    ctx,lua,s=startup(gil,patch)
    out={}
    for case in ['Canopy','LanternShell','LanternFinal']:
        if s.rectAuditCase!=case:
            for key in ['KeyboardDropKey','KeyboardInteractKey']:
                events=lua.globals().events;events[key+'Down']();events[key+'Up']()
                if ctx.state()[0].rectAuditCase==case: break
            s=ctx.state()[0]
        assert s.rectAuditCase==case,(case,s.rectAuditCase)
        for _ in range(5):ctx.update(.12)
        f,a,w,fix=snapshot(ctx,s)
        b=s.rectAuditBody
        out[case]={'pose':b.pose,'body':b.count,'fit':len(a),'width':w,'fixed640':len(fix),
                   'pixelSHA256':checksum_image(a,w)}
    return out

def fight(gil,patch):
    ctx,lua,s=startup(gil,patch)
    s.paused=False;s.holdAllyFire=True;s.actors[1].x,s.actors[2].x=812,732
    best={};counts=[];semantic=sha256();empty=lua.table()
    for tick in range(COUNT):
        frame,result,width,fixed=snapshot(ctx,s)
        pose=frame.fieldBoss.chapterBossPose
        record=[tick,pose,s.rectAuditBody.count,len(fixed),len(result),width]
        counts.append(record)
        semantic.update(json.dumps([tick,pose,frame.fieldBoss.hp,s.actors[1].hp,s.actors[2].hp,s.camera],separators=(',',':')).encode())
        if pose not in best or len(fixed)>best[pose]['fixed640']:
            best[pose]={'tick':tick,'fixed640':len(fixed),'headroom640':LIMIT-len(fixed),'fit':len(result),'width':width,'body':s.rectAuditBody.count}
        ctx.C.step(s,1/60,empty)
    assert set(best)==set(POSES)
    return best,counts,semantic.hexdigest()

def board(base,candidate,path):
    canvas=Image.new('RGB',(5*164,6*175),'#26313d')
    draw=ImageDraw.Draw(canvas)
    for i,pose in enumerate(POSES):
        a=base['poses'][pose];b=candidate['poses'][pose]
        p=profiles(a)['h48c32'];q=profiles(b)['h48c32']
        m,panels=compare(a,b,'h48c32')
        ref=render(p,runs(p));protected=locked_mask(pose,ref[:,:,3]>0)
        newer=render(q,runs(q))
        assert np.array_equal(ref[protected],newer[protected])
        overlay=ref.copy();overlay[protected,:3]=[90,255,229]
        images=[*panels[:2],panels[2],overlay]
        draw.text((3,i*175+6),pose,fill='white')
        draw.text((3,i*175+29),f'{m["rectanglesBefore"]} -> {m["rectanglesAfter"]} runs',fill='white')
        draw.text((3,i*175+52),f'p95 DE00 {m["deltaEP95"]:.2f}',fill='white')
        for j,arr in enumerate(images):
            im=Image.fromarray(arr).resize((159,149),Image.Resampling.NEAREST)
            x=(j+1)*164;y=i*175+21;canvas.paste(im,(x,y),im)
            draw.text((x,y-15),['Before','Candidate','Changed','Locked pixels'][j],fill='white')
    canvas.save(path)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('gil',type=Path);p.add_argument('patched',type=Path);p.add_argument('baseline',type=Path);p.add_argument('candidate',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    data={};trace={}
    for name,patch in [('baseline',None),('candidate',a.patched)]:
        control=controls(a.gil.resolve(),patch)
        worst,ticks,digest=fight(a.gil.resolve(),patch)
        print(name,control, worst,flush=True)
        data[name]={'control':control,'worstFixed640':worst,'semanticTrace':digest}
        trace[name]=ticks
    for case in ['LanternShell','LanternFinal']:
        assert data['baseline']['control'][case]==data['candidate']['control'][case]
    assert data['baseline']['semanticTrace']==data['candidate']['semanticTrace']
    result={'ticks':COUNT,'budget':LIMIT,'revisionSHA256':sha256(a.gil.read_bytes()).hexdigest(),'candidateSHA256':sha256(a.candidate.read_bytes()).hexdigest(),
        'patchedScriptSHA256':sha256(a.patched.read_bytes()).hexdigest(),'samples':data}
    (a.out/'acceptance.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    (a.out/'frame-counts.json').write_text(json.dumps({'columns':['tick','pose','rawBody','fixed640','fitted','fitWidth'],**trace},separators=(',',':'))+'\n',encoding='utf8')
    board(json.loads(a.baseline.read_bytes()),json.loads(a.candidate.read_bytes()),a.out/'protected-poses.png')
