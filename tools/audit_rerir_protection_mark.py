"""Drive both trial routes, check the actual drawn mark, and render it with Web HUD layout."""
import io, json, re
from pathlib import Path
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
from audit_boss_reaction_routes import C, LEVELS, ROOT, step
from runtime import native

OUT=ROOT/'evidence/rerir-three-light-mark'

def run(key):
    s=C.new(12);C.action(s,'story_start')
    C.grantExp(s,LEVELS[123]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'nod-town');C.action(s,'story_accept:stygian-rerir-commission')
    C.enterStoryNode(s,'nod-stygian-hunt');C.action(s,'stygian_start:rerir:normal:troupe')
    r=s.endgameRun;a=s.actors[1];r.stage,r.rest,r.normals=2,0,r.spec.trials.normalBetween
    r.trials[1]='queued' if key=='RR09' else 'done'
    if key=='RR13':r.trials[2]='queued'
    a.x,a.y,a.vy,a.ground=480,480,0,True
    while not r.cast:step(s)
    c=r.cast;assert c.key==key
    observed=[]; samples={};previous=-1;before=None
    for t in range(1021):
        target=next((p for p in c.pickups.values() if not p.owner),None)
        goal=target.x if target else 480
        dx=goal-a.x
        left=t>=135 and dx < -2;right=t>=135 and dx>2
        jump=t>=135 and ((target and target.y<400 and abs(dx)<100) or (not target and abs(dx)<125))
        if jump and a.ground and (a.y>440 or (not target and 'platform' in samples)):C.action(s,'jump')
        if target and target.y>400 and a.ground and a.y<450:C.action(s,'drop')
        if t==1007:before=a.hp
        step(s,left=bool(left),right=bool(right),jump=bool(jump))
        if t==1007:assert a.hp==before
        expected=c.collected==3 and c.t<1020
        pose='ground' if a.ground and a.y==480 else 'platform' if a.ground else 'high-jump' if a.y<235 and abs(a.vy)<26 else 'jump' if 400<a.y<415 else None
        capture=expected and pose and pose not in samples
        if c.collected==previous and not capture and c.t not in (1007,1008,1009,1019,1020):continue
        f=C.frame(s,'rect','h48c32');info=native(f.endgameRun.protectionMark)
        ink=[dict(d.items()) for d in f.draws.values() if d.rerirMark]
        assert len(ink)==(14 if expected else 0) and bool(info)==expected
        if info:
            x,y=info['places'][0]
            assert all(x<=d['x'] and d['x']+d['w']<=x+32 and y<=d['y'] and d['y']+d['h']<=y+32 for d in ink)
        observed.append(dict(tick=c.t,count=c.collected,phase=info and info['phase'],rects=len(ink),hp=a.hp))
        if capture:samples[pose]=dict(tick=c.t,feet=[a.x-s.camera,a.y],mark=info,draws=native(f.draws),actorHP=[[actor.hp,actor.maxhp] for actor in s.actors.values()])
        previous=c.collected
    assert len(samples)==4 and {e['count'] for e in observed}=={0,1,2,3}
    assert {e['phase'] for e in observed if e['rects']}=={0,1}
    return observed,samples

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    rows={};layout={};images=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome')
        for key in ('RR09','RR13'):
            rows[key],samples=run(key)
            for width in (390,850,1280):
                page=browser.new_page(viewport={'width':width,'height':850})
                page.set_content(re.sub(r'<script\b[^>]*>[\s\S]*?</script>','',(ROOT/'index.html').read_text('utf8'),flags=re.I))
                page.add_script_tag(content=(ROOT/'rerir-mark-layout.js').read_text('utf8').replace('export function','function'))
                for pose,sample in samples.items():
                    proof=page.evaluate("""p=>{
                      const $=id=>document.getElementById(id);
                      for(const [i,h] of p.actorHP.entries()) $('a'+(i+1)).innerHTML='<small>'+(i?'AI 同行':'操作中')+'</small><strong>'+(i?'アンバー':'旅人')+' <small>'+h.join(' / ')+'</small></strong><div class="bar"></div>';
                      for(const id of ['endgameRun','stygianBattle','stygianMechanic'])$(id).hidden=false;
                      $('stygianMechanic').textContent=p.key+' ｜ 光 3 / 3';
                      $('stygianHealth').textContent='第二幕　深淵の長槍　HP 2470 / 2470';
                      const cv=$('game'),c=cv.getContext('2d'),shift=rerirMarkShift(p.mark,cv);
                      if(!shift)throw new Error('No position');
                      const [lx,ty]=p.mark.places[0];const x=lx+shift.x,y=ty+shift.y;
                      const screen=cv.getBoundingClientRect(),l=screen.x+x*screen.width/960,t=screen.y+y*screen.height/540,
                        r=l+32*screen.width/960,b=t+32*screen.height/540;
                      for(const q of ['#a1','#a2','.location','#stygianMechanic','#stygianHp','#stygianHealth']){
                        const h=document.querySelector(q).getBoundingClientRect();
                        if(h.width&&l<h.right&&r>h.left&&t<h.bottom&&b>h.top)throw new Error(q);
                      }
                      c.fillStyle='#392639';c.fillRect(0,0,960,540);
                      c.fillStyle='#936e91';c.fillRect(0,480,960,3);c.fillRect(380,372,200,3);
                      for(const d of p.draws){
                        c.save();c.globalAlpha=d.opacity??1;
                        if(d.kind==='rect'){c.fillStyle=d.color;c.translate(d.x+(d.rerirMark?shift.x:0),d.y+(d.rerirMark?shift.y:0));if(d.rotation)c.rotate(d.rotation);c.fillRect(0,0,d.w,d.h)}
                        if(d.kind==='text'){c.font='bold '+d.size+'px sans-serif';c.textAlign='center';c.fillStyle=d.color;c.fillText(d.text,d.x,d.y)}
                        c.restore();
                      }
                      return {x,y,shift};
                    }""",dict(sample,key=key))
                    layout[f'{key}/{width}/{pose}']=dict(**proof,tick=sample['tick'],feet=sample['feet'])
                    if key=='RR09' and ((width==1280 and pose in ('ground','jump','platform')) or (width==390 and pose=='high-jump')):
                        img=Image.open(io.BytesIO(page.locator('.game').screenshot())).convert('RGB')
                        img.thumbnail((550,380));images.append((f'{width}px  {pose}   t={sample["tick"]}',img))
                page.close()
        browser.close()
    output=Image.new('RGB',(1100,820),'#202b34');draw=ImageDraw.Draw(output)
    for i,(label,img) in enumerate(images):
        x,y=(i%2)*550,(i//2)*410;draw.text((x+4,y+3),label,fill='white');output.paste(img,(x,y+20))
    output.save(OUT/'web.png')
    (OUT/'web.json').write_text(json.dumps(dict(trials=rows,layout=layout),indent=2)+'\n','utf8')
if __name__=='__main__':main()

