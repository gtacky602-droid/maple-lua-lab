"""Extract the visible mechanisms from the actual Lua weekly controllers."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experience import LEVELS
from runtime import native, runtime
from savegame import validate_save

ROOMS = ('buried-weaving-room', 'tide-calibration-hall', 'mond-gate-chess-court', 'narwhal-inner-echo')
PROFILES = ('legacy','h48c32','h32c16')
ENTRANCES = {
    'buried-weaving-room': ('liyue-harbor','loom-stopped'),
    'tide-calibration-hall': ('liyue-harbor','surveyor-inspection'),
    'mond-gate-chess-court': ('mond-town','gate-weekly-commission'),
}


def sprite_part(entity_id, name, species, filename, d):
    art = json.loads((ROOT/'assets'/filename).read_text('utf8'))
    assert (art['source'],art['box']) == (d['source'],d['box'])
    return dict(id=entity_id,name=name,species=species,file=filename,x=d['x'],y=d['y'],
                flip=d['flip'],h=d['h'],anchorX=d['anchorX'],
                **({'bodyBand': d['bodyBand']} if 'bodyBand' in d else {}))


def primitives(part, draws):
    part['marks'] = [dict(d, x=d['x']-part['x'],y=d['y']-part['y']) for d in draws]
    return part


def components(node,w,z,frame):
    ds=native(frame.draws)
    info=frame.weeklyBoss
    sprites=[d for d in ds if d['kind']=='boss_sprite']
    labels=[d for d in ds if d['kind']=='text' and d['y']>100]
    pads=[d for d in ds if d['kind']=='rect']
    parts=[]
    captions=[d for d in ds if d['kind']=='text' and d['y']<=100]
    if node=='buried-weaving-room':
        body,left,right=sprites
        form='open' if info.stage=='open' else 'closed'
        species='loom-body-open' if form=='open' else 'loom-body'
        parts.append(sprite_part(z.id,'織機の本体',species,f'twin-shuttle-loom-{form}-sprites-v1.json',body))
        for n,(shuttle,d,label) in enumerate(zip(info.shuttles.values(),(left,right),labels,strict=True)):
            species='loom-shuttle-'+('left' if n==0 else 'right')
            form='broken' if shuttle.broken else 'shuttle'
            if shuttle.broken:
                species+='-broken'
            part=sprite_part('boss-'+str(shuttle.id),shuttle.name,species,f'twin-shuttle-loom-{form}-sprites-v1.json',d)
            parts.append(primitives(part,[label]))
    elif node=='tide-calibration-hall':
        for i,(x,rect,label) in enumerate(zip(info.cleansePads.values(),pads,labels,strict=True)):
            key='calibration-pad-'+('left' if i==0 else 'right')
            part=dict(id=key,species=key,name=('左' if i==0 else '右')+'の解除床',x=x,y=z.floorY,
                      flip=False,h=18,box=[0,0,rect['w'],18])
            parts.append(primitives(part,[rect,label]))
        form=('meter','pendulum','stand')[info.stage-1]
        name=('測距機構','振り子機構','排水制御機構')[info.stage-1]
        parts.append(sprite_part(z.id,name,'surveyor-'+form,f'tide-surveyor-{form}-sprites-v1.json',sprites[0]))
    elif node=='mond-gate-chess-court':
        if sprites:
            for kind,title,entity,d in zip(('king','queen'),('キング','クイーン'),(w.king,w.queen),sprites,strict=True):
                file=f'gate-weekly-{kind}-sprites-v1.json'
                parts.append(sprite_part('boss-'+str(entity.id),title,'gate-royal-'+kind,file,d))
        else:
            king,=info.gate.bodies.values()
            assert king.kind=='king' and len(ds)==len(pads)
            figures=[('boss-'+str(w.king.id),'gate-king-piece','駒王',king.x)]
            if info.gate.pawns:
                figures.extend((f'gate-pawn-{i}',f'gate-pawn-{i}',f'ポーン {i}',pawn.x)
                               for i,pawn in enumerate(info.gate.pawns.values(),1))
            for i,(entity,species,name,x) in enumerate(figures):
                marks=pads[i*8:i*8+8]
                height=z.floorY-min(d['y'] for d in marks)
                width=max(d['x']+d['w'] for d in marks)-min(d['x'] for d in marks)
                part=dict(id=entity,species=species,name=name,x=x,y=z.floorY,flip=False,h=height,box=[0,0,width,height])
                parts.append(primitives(part,marks))
            captions.extend(pads[len(figures)*8:])
    else:
        assert info.narwhalStage=='inner' and info.narwhal.entries==1
        parts.append(sprite_part('boss-'+str(z.entity+9),'黒い幻影','narwhal-inner-phantom',
                                 'narwhal-phantom-idle-sprites-v1.json',sprites[0]))
    return dict(parts=parts,captions=captions)


def build():
    lua,core=runtime()
    advance=lua.eval('function(C,s,n) for i=1,n do C.step(s,1/60,{}) end end')
    specs=json.loads((ROOT/'content/weekly-boss-spawns.json').read_bytes())['weeklyBosses']
    scenes={}
    work=ROOT/'work/weekly-mechanisms';work.mkdir(exist_ok=True,parents=True)

    def step(state,n=1):
        advance(core,state,n)

    def wait(state,condition):
        for _ in range(1200):
            if condition():
                return
            step(state)
        raise AssertionError(state.story.node)

    def hit(state,target,damage):
        core.resolveCast(state,lua.table_from(dict(id=1,x=target.x,y=480,atk=damage,radial=True,range=150,limit=1,
            targetId=target.id,mult=1,dir=1,element='physical',gain=0,color='#b5ffe9',critRate=0)))

    def capture(state,slot,spec,name):
        node=state.story.node
        scene=components(node,slot,spec,core.captureWeeklyScenery(state,'sprite','legacy'))
        ref={}
        for quality in ('png',*PROFILES):
            mode='sprite' if quality=='png' else 'rect'
            profile='legacy' if quality=='png' else quality
            draws=native(core.captureWeeklyScenery(state,mode,profile).draws)
            combat=iter(native(core.frame(state,mode,profile).draws))
            assert all(any(d==actual for actual in combat) for d in draws),(node,name,quality)
            ref[quality]=draws
        (work/(name+'.json')).write_text(json.dumps(ref,separators=(',',':')),'utf8')
        return scene

    for node in ROOMS:
        state=core.new(12)
        core.action(state,'story_start')
        inside=node=='narwhal-inner-echo'
        if not inside:
            hub,quest=ENTRANCES[node]
            minimum=next(row['level'] for row in specs if row['node']==node)
            core.grantExp(state,LEVELS[minimum-1]['maple_reference_total_exp_to_reach'],'quest')
            core.enterStoryNode(state,hub)
            (work/(node+'-save.json')).write_text(
                json.dumps(validate_save(native(core.checkpoint(state)))),'utf8')
            core.action(state,'story_accept:'+quest)
        core.enterStoryNode(state,'narwhal-star-sea' if inside else node)
        slot,spec=core.currentWeeklyBoss(state)
        if inside:
            # Trigger the normal swallow transition and capture the first actionable interior frame.
            slot.h,slot.queued=100,True
            step(state,1+spec.moves.WV07.total)
        assert state.story.node==node
        scene=scenes[node]=capture(state,slot,spec,node)
        if inside:
            continue
        scene['views']={}
        state.actors[2].hp=0

        def view(name,label):
            scene['views'][name]={**capture(state,slot,spec,node+'-'+name),'label':label,'order':len(scene['views'])}

        if node=='buried-weaving-room':
            step(state,spec.noticeTicks+1)
            hit(state,slot.shuttles[1],80)
            assert slot.shuttles[1].hp==0 and slot.shuttles[2].hp>0 and not slot.openUntil
            view('left-broken','左の杼を破壊')
            hit(state,slot.shuttles[2],80)
            step(state)
            assert slot.openUntil and not slot.primary.invulnerable
            view('core-open','二つの杼を破壊・芯が露出')
        elif node=='tide-calibration-hall':
            step(state,spec.noticeTicks+1)
            for stage,damage,name,label in ((2,240,'pendulum','振り子'),(3,250,'drain','排水制御')):
                hit(state,slot.primary,damage)
                wait(state,lambda:slot.stage==stage and slot.transition==0 and not slot.cast)
                view(name,label)
        else:
            actor=state.actors[1]
            actor.x=735
            step(state,spec.noticeTicks+2)
            assert slot.cast.key=='WT03' and slot.cast.t==1
            view('pawns','ポーンの誘導')
            wait(state,lambda:slot.phase=='exposure')
            for body,next_stage in ((slot.king,'queen'),(slot.queen,'finish'),(slot.king,'royal')):
                actor.x,actor.y,actor.vy,actor.ground=body.x-59,480,0,True
                actor.dir,actor.atk,actor.lock,actor.cd.normal=1,10000,0,0
                assert core.attack(state,actor,'normal')
                wait(state,lambda:slot.stage==next_stage)
            view('royal','キングとクイーン')
    state=core.new(12)
    core.action(state,'story_start')
    core.enterStoryNode(state,'primal-fire-sundered-forge')
    _,spec=core.currentWeeklyBoss(state)
    return scenes, {'primal_fire':native(core.primalOpeningWings(spec))}


if __name__=='__main__':
    result,visuals=build()
    (ROOT/'content/weekly-opening-parts.json').write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n','utf8')
    (ROOT/'content/weekly-opening-visuals.json').write_text(json.dumps(visuals,separators=(',',':'))+'\n','utf8')
    print({n:[p['name'] for p in scene['parts']] for n,scene in result.items()})
