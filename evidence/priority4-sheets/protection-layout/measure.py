"""Measure RR09/RR13 positions with real Lua movement and Web DOM layout."""
import argparse, base64, hashlib, io, json, math, re, sys
from pathlib import Path
from collections import deque
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
sys.path[:0] = [str(ROOT/'tools'),str(ROOT)]
from audit_boss_reaction_routes import C, LEVELS, step

def frames(card):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[123]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'nod-town')
    C.action(s,'story_accept:stygian-rerir-commission')
    C.enterStoryNode(s,'nod-stygian-hunt')
    C.action(s,'stygian_start:rerir:normal:troupe')
    a=s.actors[1]
    r=s.endgameRun
    r.stage,r.rest,r.normals=2,0,r.spec.trials.normalBetween
    r.trials[1]='queued' if card=='RR09' else 'done'
    if card=='RR13':r.trials[2]='queued'
    a.x,a.y,a.vy,a.ground=480,480,0,True
    while not r.cast:step(s)
    c=r.cast
    assert c.key==card
    states={}
    for t in range(925):
        left=right=jump=False
        if t>=135:
            target=next((p for p in c.pickups.values() if not p.owner),None)
            if target:
                dx=target.x-a.x
                left,right=dx < -2,dx > 2
                jump=target.y<400 and abs(dx)<100
                if jump and a.ground and a.y>440:C.action(s,'jump')
                if target.y>400 and a.ground and a.y<450:C.action(s,'drop')
            elif c.collected==3:
                dx=480-a.x
                left,right=dx < -2,dx > 2
                jump=abs(dx)<125
                if jump and a.ground and (a.y>440 or 'platform' in states):C.action(s,'jump')
        step(s,left=left,right=right,jump=jump)
        if c.collected!=3:continue
        label='ground' if a.ground and a.y==480 else 'platform' if a.ground and a.y<440 else 'high-jump' if a.y<235 and abs(a.vy)<26 else 'jump' if not a.ground and 400<a.y<415 else ''
        if not label or label in states:continue
        f=C.frame(s,'rect','h48c32')
        d=[dict(v.items()) for v in f.draws.values()]
        assert all(i['kind'] in ('text','rect') for i in d),set(i['kind'] for i in d)
        mark=next(i for i in d if i.get('text')=='▼')
        hp=[(i['x'],i['y'],i['x']+i['w'],i['y']+i['h']) for i in d if i.get('color')=='#45645d']
        states[label]=dict(tick=c.t,x=round(a.x-s.camera,2),y=round(a.y,2),arrow=[mark['x'],mark['y']],hp=hp,ally=[s.actors[2].x-s.camera,s.actors[2].y],draws=d)
        if len(states)==4:break
    assert len(states)==4,states.keys()
    return states

def extract(im,box):
    tile=im.crop(box).convert('RGBA')
    # Remove neutral paper background and central hole. Do not key the white
    # interiors of the three small gems bounded by their dark/gold outlines.
    w,h=tile.size
    for initial in [(0,0),(w//2,h//2)]:
        stack=deque([initial]);seen=set()
        while stack:
            x,y=stack.popleft()
            if not(0<=x<w and 0<=y<h) or (x,y) in seen:continue
            seen.add((x,y))
            r,g,b,_=tile.getpixel((x,y))
            if min(r,g,b)<202 or max(r,g,b)-min(r,g,b)>25:continue
            tile.putpixel((x,y),(0,0,0,0))
            stack.extend(((x-1,y),(x+1,y),(x,y-1),(x,y+1)))
    return tile.crop(tile.getbbox()).resize((32,32),Image.Resampling.NEAREST)

def uri(img):
    b=io.BytesIO();img.save(b,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()

def touches(a,b,pad=2):
    return a[0]<b[2]+pad and b[0]<a[2]+pad and a[1]<b[3]+pad and b[1]<a[3]+pad

def choose(x,y,occupied):
    for dx,dy in [(36,-125),(-36,-125),(54,-90),(-54,-90),(65,-75),(-65,-75),(65,-40),(-65,-40),(65,-18),(-65,-18),(65,-8),(-65,-8),(0,-158)]:
        l,t=round(x+dx-16),round(y+dy-16);box=[l,t,l+32,t+32]
        if l>=2 and t>=2 and box[2]<=958 and box[3]<=538 and not any(touches(box,b) for b in occupied):
            return box
    return None

def main():
    p=argparse.ArgumentParser();p.add_argument('sheet',type=Path);args=p.parse_args()
    source=Image.open(args.sheet)
    boxes=[(313,809,489,984),(536,794,749,994)]
    icons=[extract(source,b) for b in boxes]
    styles=(ROOT/'index.html').read_text('utf8')
    html=re.sub(r'<script\b[^>]*>[\s\S]*?</script>','',styles,flags=re.I)
    js=(OUT/'draw.js').read_text('utf8')
    records={}
    preview=Image.new('RGB',(960,4*310),'#192532')
    pen=ImageDraw.Draw(preview)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',args=['--disable-gpu'])
        for card in ('RR09','RR13'):
            states=frames(card)
            for width in (1280,850,390):
                page=browser.new_page(viewport={'width':width,'height':920})
                page.set_content(html,wait_until='domcontentloaded')
                hud=page.evaluate(js,card)
                for i,(name,row) in enumerate(states.items()):
                    x,y=row['x'],row['y'];ax,ay=row['arrow']
                    reserved=dict(hud=hud,arrow=[ax-12,ay-20,ax+12,ay+4],
                                  bodyAndRing=[x-45,y-105,x+45,y+10],enemyHeadHP=row['hp'],allyBody=[row['ally'][0]-38,row['ally'][1]-95,row['ally'][0]+38,row['ally'][1]+3])
                    avoid=[b for b in hud.values() if b]+[reserved['arrow'],reserved['bodyAndRing'],reserved['allyBody']]+row['hp']
                    box=choose(x,y,avoid)
                    central=[round(x)-16,round(y)-134,round(x)+16,round(y)-102]
                    assert box and not any(touches(box,b) for b in avoid), (card,width,name,x,y,avoid)
                    records[f'{card}/{width}/{name}']=dict(tick=row['tick'],feet=[x,y],box=box,reserved=reserved,centerOverlapsArrow=touches(central,reserved['arrow'],0))
                    # Negative control: a nearby damaged enemy's 40 x 4 head bar crosses the first choice.
                    # Keep this separate from RR09/13, which drew no enemy head bars in these scenes.
                    bar=[box[0]-4,box[1]+12,box[0]+36,box[1]+16]
                    other=choose(x,y,avoid+[bar])
                    records[f'{card}/{width}/{name}']['headBarStress']={'injected':bar,'alternative':other}
                    assert touches(bar,box) and other and not touches(bar,other)
                    if card=='RR09' and (width==1280 or (width==390 and name=='high-jump')):
                        param=dict(draws=row['draws'],box=box,icons=[uri(a) for a in icons],arrow=reserved['arrow'])
                        page.evaluate('(p)=>window.drawSample(p)',param)
                        img=Image.open(io.BytesIO(page.locator('.game').screenshot())).convert('RGB')
                        if width==390:
                            img.save(OUT/'narrow-high-jump.png')
                            continue
                        img.thumbnail((480,285))
                        preview.paste(img,(0,i*310+22))
                        param.update(second=True)
                        page.evaluate('(p)=>window.drawSample(p)',param)
                        img=Image.open(io.BytesIO(page.locator('.game').screenshot())).convert('RGB')
                        img.thumbnail((480,285));preview.paste(img,(480,i*310+22))
                        pen.text((4,i*310+3),f'{name}   tick {row["tick"]}   feet ({x},{y})   mark {box}   frames 1 / 2',fill='white')
                page.close()
        browser.close()
    preview.save(OUT/'overlay.png')
    res=dict(canvas=[960,540],logicalIcon=[32,32],minimumGap=2,sheetSHA256=hashlib.sha256(args.sheet.read_bytes()).hexdigest(),sourceBoxes=boxes,sourceMode=source.mode,cases=records)
    (OUT/'layout.json').write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n','utf8')
if __name__=='__main__':main()
