"""Inspect the earned P2 WA03 landing from normal, delayed input."""
import hashlib
import json
import subprocess
from pathlib import Path

OUT=Path(__file__).resolve().parents[1]/"evidence/p2-wolf-human-policy/landing-wa03"
MAIN="e961a866"
ROOT=OUT.parents[2]

def source_receipt():
    def at(ref,file):
        return subprocess.check_output(['git','show',f'{ref}:{file}'],cwd=ROOT).decode()
    def block(s,start,end):return s[s.index(start):s.index(end,s.index(start))]
    def spec(ref):
        data=json.loads(at(ref,'content/weekly-boss-spawns.json'))
        def walk(v):
            if isinstance(v,dict):
                if 'WA03' in v:return v['WA03']
                for x in v.values():
                    found=walk(x)
                    if found:return found
            elif isinstance(v,list):
                for x in v:
                    found=walk(x)
                    if found:return found
        return walk(data)
    refs=['a12bcf81',MAIN]
    receipts=[]
    for ref in refs:
        wolf=at(ref,'weekly-andrius.lua')
        field=at(ref,'field-bosses.lua')
        dmg=[line.strip() for line in wolf.splitlines() if "elseif m.kind=='leap' and t>=108" in line]
        assert len(dmg)==1
        markers=dict(target=block(wolf,' local function target(s)',' local function remove'),lock=block(wolf,"  elseif m=='leap' then","  elseif m=='dash' then"),
                     movement=block(wolf,"  if m.kind=='leap' then","  elseif m.kind=='dash' then"),
                     fixTick=next(l.strip() for l in wolf.splitlines() if 'if t==m.lock ' in l),hit=dmg[0],area=block(wolf,' local function area(s',' local function capsule(s'),
                     draw=block(wolf,'   if c.left and tellEnd','   if m=='),line=block(wolf,' local function line(f',' local function ' + wolf.split(' local function line(f',1)[1].split(' local function ',1)[1].split('(')[0]+'('),
                     hitField=block(field,' function C.hitFieldArea(', ' function C.fieldLaneImpact'),endOfLine='leap=120' in wolf)
        receipts.append(dict(ref=ref,move=spec(ref),hashes={k:hashlib.sha256(str(v).encode()).hexdigest() for k,v in markers.items()}))
    assert receipts[0]['move']==receipts[1]['move'] and receipts[0]['hashes']==receipts[1]['hashes'],receipts
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'source-parity.json').write_text(json.dumps(receipts,indent=2,ensure_ascii=False)+'\n',encoding='utf8')

def mark(frame):
    tiles=[d for d in frame.get('draws',[]) if d.get('kind')=='rect' and d.get('color')=='#74ddff' and d.get('h')==3 and d.get('w')==9 and d.get('y')==476]
    if not tiles:return None
    xs=sorted({d['x'] for d in tiles})
    if len(xs)!=12 or any(b-a!=16 for a,b in zip(xs,xs[1:])):return None
    return dict(bounds=[xs[0],xs[-1]+9],shade='#74ddff')

def attach(env):
    return env['lua'].execute("""return function(C)
    local log={activeFrames={},actions={}}
    local area,action=C.hitFieldArea,C.action
    local function actors(s)
     local out={}
     for i,a in ipairs(s.actors) do out[i]={x=a.x,y=a.y,hp=a.hp,ground=a.ground,inv=a.inv,dir=a.dir,dodgeCd=a.cd.dodge or 0} end
     return out
    end
    C.hitFieldArea=function(s,src,seen,left,right,top,damage,bottom,onDamage,skill)
     if src.damageSkill~='WA03' then return area(s,src,seen,left,right,top,damage,bottom,onDamage,skill) end
     local w=C.currentWeeklyBoss(s)
     local c=w.cast
     local entry={time=s.t,cast=c.tick,active=s.active,from=c.origin,facing=c.dir,center=c.center,
       footprint={left,right,top,bottom or src.y},before=actors(s)}
     area(s,src,seen,left,right,top,damage,bottom,onDamage,skill)
     entry.after=actors(s);log.activeFrames[#log.activeFrames+1]=entry
    end
    C.action=function(s,key)
     local w=C.currentWeeklyBoss(s)
     local c=w and w.cast
     if c and c.move.id=='WA03' and (key=='jump' or key=='drop' or key=='dodge') then
      local entry={time=s.t,cast=c.tick,key=key,active=s.active,before=actors(s)}
      local result=action(s,key);entry.after=actors(s);log.actions[#log.actions+1]=entry;return result
     end
     return action(s,key)
    end
    return log
    end""")(env['core'])

def instrument(driver,plan):
    driver=driver.replace(' const queue=',' const landingFrames=[];\n const queue=')
    driver=driver.replace('  if(w?.move==="WA08")blades.push', '''  if(w?.move==="WA03")landingFrames.push({tick,cast:w.tick,seen:w.visible,poses:f.actors.map(a=>[a.x,a.y,a.ground,a.hp,a.inv]),input,actions,body:[w.x,w.y]});
  if(w?.move==="WA08")blades.push''').replace('milestones,cues,usage,blades,inputCheck};','milestones,cues,usage,blades,inputCheck,landingFrames};')
    return driver
