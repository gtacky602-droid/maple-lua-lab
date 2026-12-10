"""Capture WA10 from the production Lua renderer before/after the body deformation."""
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw
from experience import LEVELS
from runtime import ROOT, native, runtime

lua, core = runtime()
state = core.new(12)
core.action(state, 'story_start')
core.grantExp(state, LEVELS[23]['maple_reference_total_exp_to_reach'], 'quest')
core.enterStoryNode(state, 'mond-town')
core.action(state, 'story_accept:andrius-weekly-commission')
core.enterStoryNode(state, 'andrius-wolf-ring')
spec = next(b for b in json.loads((ROOT/'content/weekly-boss-spawns.json').read_text(encoding='utf8'))['weeklyBosses'] if b['controller']=='andrius')
wolf = state.weeklySlots[spec['id']]
wolf.phase, wolf.awakened, wolf.transitioned, wolf.stage = 'combat', True, True, 'P2'
wolf.cast = lua.table_from(dict(move=spec['moves']['WA10'], tick=0, origin=wolf.primary.x,
    originY=wolf.primary.y, dir=wolf.primary.dir, variant='melee', total=252,
    seen=[{}, {}, {}], counts={}, bolts={}), recursive=True)
actor = state.actors[1]
actor.x, actor.y, actor.ground, actor.inv = wolf.primary.x, 480, True, 0
state.actors[2].hp = 0
normal = core.drawAndriusWeeklyArt
static = lua.eval('function(fn) return function(f,x,y,p,h,m,q,d,o) return fn(f,x,y,p,h,m,q,d,o,nil) end end')(normal)
empty = lua.table()
times = [96,108,121,138,151,168,192]
report = []
out = Image.new('RGB', (240*len(times), 2*180+26), '#172630')
images = {}
def capture(commands):
    image = Image.new('RGBA',(960,540))
    for d in commands:
        if d.get('kind') != 'boss_sprite' or 'andrius-' not in d.get('source',''):
            continue
        source = d['source']
        if source not in images: images[source] = Image.open(ROOT/'assets'/source).convert('RGBA')
        x,y,w,h = d['box']
        piece = images[source].crop((x,y,x+w,y+h))
        if d['flip']: piece = piece.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        left, top = round(d['x']-d['w']*d['anchorX']), round(d['y']-d['h'])
        width, height = round(d['x']+d['w']*(1-d['anchorX']))-left, round(d['y'])-top
        if min(width,height)>0: image.alpha_composite(piece.resize((width,height),Image.Resampling.NEAREST),(left,top))
    return image
for frame in range(1,max(times)+1):
    core.step(state,1/60,empty)
    if frame not in times: continue
    assert wolf.cast.tick == frame and wolf.cast.move.id == 'WA10'
    pair=[]
    for draw in [static,normal]:
        core.drawAndriusWeeklyArt = draw
        commands=native(core.frame(state,'sprite','legacy').draws)
        pair.append((capture(commands),[d for d in commands if 'andrius-' not in d.get('source','')]))
    assert pair[0][1] == pair[1][1], 'non-body FX or HUD changed'
    baseline, changed = [p[0] for p in pair]
    diff=sum(a!=b for a,b in zip(baseline.getdata(),changed.getdata()))
    assert (diff>0) == (frame<192)
    box=baseline.getbbox()
    assert box[3]==changed.getbbox()[3]
    center=round(wolf.primary.x-state.camera)
    col=times.index(frame)
    for row,obj in enumerate([baseline,changed]):
        tile=obj.crop((center-170,265,center+170,500)).resize((240,166),Image.Resampling.NEAREST)
        out.paste(tile,(240*col,22+180*row),tile)
    ImageDraw.Draw(out).text((240*col+5,5),f'WA10 tick {frame}',fill='white')
    report.append(dict(tick=frame,changedBodyPixels=diff,baselineBounds=box,animatedBounds=changed.getbbox(),playerHP=actor.hp,
        nonBodyCommandHash=hashlib.sha256(json.dumps(pair[0][1],sort_keys=True).encode()).hexdigest()))
p=ROOT/'evidence'
out.save(p/'andrius-wa10-body-comparison.png')
(p/'andrius-wa10-body-comparison.json').write_text(json.dumps({'rows':['static','animated'],'pulseTicks':[108,138,168],'frames':report},indent=2)+'\n',encoding='utf8')
