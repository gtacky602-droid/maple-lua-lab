return function(C,D)
 local controller={}
 local previousAvoid=C.aiAvoidTarget
 local mint,gold,shadow='#c2ecc2','#f4dd98','#534f3a'
 -- Attack colour: drawn only on ticks that test a hit, around exactly the tested area.
 local strike='#ffb27a'
 local function clamp(x,lo,hi) return math.max(lo,math.min(hi,x)) end
 local function ownLog(s,w,key,actor,n) C.combatEvent(s,'apep:'..key,actor or 0,w.primary.id,n or 0) end
 local function log(s,w,key,actor,n)
  for _,party in ipairs(s.parties or {s}) do ownLog(party,w,key,actor,n) end
 end
 local function player(s) return s.actors[s.active] end
 local function owner(s,a) return s.actorOwners and s.actorOwners[a] or s end
 local function band(x,r,y,h) return {lo=x-r,hi=x+r,y=y,h=h} end
 local function inside(a,b)
  return a.hp>0 and a.x>=b.lo and a.x<=b.hi and a.y<=b.y+5 and a.y>=b.y-b.h
 end
 local function remove(s,e)
  for i=#s.enemies,1,-1 do if s.enemies[i]==e then table.remove(s.enemies,i) end end
 end
 local function relocate(w,x,y,h)
  local e=w.primary
  e.x,e.y,e.hitTop,e.hitBottom=x,y,y-h,y
  for i,part in ipairs(w.parts) do part.x=x+(i==1 and -118 or 118);part.y=y;part.hitTop=y-105;part.hitBottom=y end
 end
 local function targetable(w,enable)
  local e=w.primary
  e.underground=not enable;e.invulnerable=not enable;e.noAutoTarget=not enable
  for _,part in ipairs(w.parts) do part.underground=not enable;part.invulnerable=not enable end
 end
 local function phase(s,w,spec,stage,card)
  D.clear(s,w);w.stage=stage;w.phase=stage;w.stageTick=0;w.cast=nil;w.wave=nil;w.rest=spec.restTicks
  if stage~='weak' then w.domeResult=nil end
  local live=stage=='dark' or stage=='prime' or stage=='shelter' or stage=='weak'
  relocate(w,spec.center,spec.floorY,135);targetable(w,live)
  if stage=='defense' then D.start(s,w,spec) end
  if stage=='shelter' then w.wave={t=0,hits={}};w.lastDome=w.clock;w.normal=0 end
  if card then log(s,w,card) end
 end
 local function contact(s,w,spec,cast,mult,color,element)
  local e=w.primary
  if e.invulnerable or e.hp<=0 then return false end
  local r=C.enemyResistance(cast,e,element)
  if r>=1 then return false end
  local n,critical=C.enemyHitDamage(s,cast,e,mult,element,r)
  local barrier=w.stage=='dark' and spec.primeHp or 0
  n=math.min(n,e.hp-barrier)
  if n<=0 then return false end
  s.hits=s.hits+1;s.damage=s.damage+n
  C.combatNumber(s,e,critical and n..'!' or n,color)
  C.combatEvent(s,'hit',cast.id,e.id,n,cast.key)
  local hit=s.events[#s.events];hit.element=element;hit.critical=not not critical;hit.reaction=cast.reaction or false
  if s.coop then C.coopContact(s,e,cast.id) end
  if n==e.hp then C.defeatEnemy(s,e,cast.id)
  else
   e.hp=e.hp-n
   if barrier>0 and e.hp==barrier then
    phase(s,w,spec,'expose','WP05')
    e.aura=nil;e.applicationClocks=nil;e.burning=nil
   elseif C.afterElementHit then C.afterElementHit(s,cast,e,cast.applicationElement or element,element,n) end
  end
  return true
 end
 function controller.spawn(s,w,spec)
  w.clock,w.remainder=0,0;w.index=1;w.normal=0;w.lastDome=-math.huge;w.parts={}
  w.actorX=setmetatable({},{__mode='k'})
  phase(s,w,spec,'dark');w.rest=spec.noticeTicks
  w.primary.dir=-1
  w.primary.onCastContact=function(state,cast,_,mult,color,element) return contact(state,w,spec,cast,mult,color,element) end
 end
 function controller.attach(s,w,spec)
  remove(s,w.primary);s.enemies[#s.enemies+1]=w.primary
  for _,e in ipairs(w.parts) do remove(s,e) end
  w.parts={}
  for i=1,2 do
   local e={id=spec.entity+i,sharedHealth=w.primary,custom=true,boss=true,noRewards=true,noAutoTarget=true,weeklyPart=true,
     hp=1,maxhp=1,respawn=math.huge,warning=0,onCastContact=w.primary.onCastContact}
   w.parts[#w.parts+1]=e;s.enemies[#s.enemies+1]=e
  end
  relocate(w,spec.center,spec.floorY,135)
  targetable(w,w.stage=='dark' or w.stage=='prime' or w.stage=='shelter' or w.stage=='weak')
  s.grappleNodes={};s.selectedGrapple=nil
  for _,a in ipairs(s.actors) do a.grapple=nil end
 end
 function controller.cleanup(s,w)
  D.clear(s,w);w.cast=nil;w.wave=nil;w.actorX=nil;w.domeResult=nil
  for _,e in ipairs(w.parts) do remove(s,e) end
  w.parts={};remove(s,w.primary);w.primary.underground=true
 end
 function controller.interact(s,w,spec,key)
  if w.stage=='failed' and key=='encounter_interact' and not s.auto and player(s).hp>0 then
   phase(s,w,spec,'defense','WP06')
   return true
  elseif w.stage=='defense' then return D.interact(s,w,key) end
  return false,'condition_unmet'
 end
 function controller.leaveCoop(s,w)
  if w.defense then w.defense.wallOrders[s]=nil end
 end
 local function commit(s,w,spec,c)
  local e=w.primary;local a=not s.parties and player(s) or e
  local distance=math.huge
  for _,party in ipairs(s.parties or {}) do
   local hero=player(party);local dx=math.abs(hero.x-e.x)
   if hero.hp>0 and dx<distance then a,distance=hero,dx end
  end
  c.dir=a.x>=e.x and 1 or -1;e.dir=c.dir;c.origin=e.x
  c.target=clamp(a.x,168,792)
  -- The dark body resurfaces at the target with poses up to 288 px long either way: keep it where
  -- they stay on screen (spec.darkSurface, evidence/apep-weekly-pose-audit.json).
  if c.id=='WP03' and w.stage=='dark' then c.target=clamp(a.x,spec.darkSurface[1],spec.darkSurface[2]) end
  c.y=a.y<=382 and 355 or spec.floorY
  if c.id=='WP04' then
   c.points={clamp(c.target-145,123,837),clamp(c.target+135,123,837),
      clamp(c.target-64,123,837),clamp(c.target+69,123,837)}
  elseif c.id=='WP15' then
   local lo,hi=123,837
   if c.y<spec.floorY then
    lo,hi=123,248
    if a.x>480 then lo,hi=714,836 end
   end
   c.points={clamp(a.x-95,lo,hi),clamp(a.x+95,lo,hi),clamp(a.x,lo,hi)}
  end
 end
 local function start(s,w,spec,key)
  local c={key=key,id=key:sub(1,4),t=0,move=spec.moves[key],hits={},shots={}}
  commit(s,w,spec,c);w.cast=c;w.phase='tell';log(s,w,key)
 end
 local function shape(spec,c,i)
  local x,y,d,id=c.origin,spec.floorY,c.dir,c.id
  if id=='WP01' then
   local a,b=x+d*16,x+d*(i==1 and 211 or 238)
   return {lo=math.min(a,b),hi=math.max(a,b),y=y,h=96}
  elseif id=='WP02' then
   local xs={112,159,181,134}
   return band(x+d*xs[i],i==4 and 88 or 66,y,i==3 and 58 or 98)
  elseif id=='WP03' then return i==1 and band(c.target,86,y,114) or band(c.target+d*92,107,y,99)
  elseif id=='WP04' then return band(c.points[i],40,y,91)
  elseif id=='WP15' then return band(c.points[i],62,c.y,98) end
 end
 local function hit(s,w,spec,c,group,a,x,amount)
  if w.primary.hp<=0 then return end
  local hits=c.hits[group]
  if not hits then hits={};c.hits[group]=hits end
  if hits[a] then return end
  hits[a]=true
  local party=owner(s,a)
  local damage=C.damageActor(party,a,amount,{id=w.primary.id,x=x,y=spec.floorY,damageElement='dendro'},true,true,c.id)
  if damage>0 then
   ownLog(party,w,c.id..':hit',a.id,group)
  end
  return damage
 end
 local function runCast(s,w,spec,c)
  c.t=c.t+1
  if c.t==c.move.locks[1] then commit(s,w,spec,c);log(s,w,c.key..':lock') end
  if c.id=='WP03' then
   if c.t==48 then targetable(w,false)
   elseif c.t==150 then relocate(w,c.target,spec.floorY,135);targetable(w,true) end
  end
  w.phase=c.t>=c.move.recovery and 'recovery' or 'tell'
  for i,win in ipairs(c.move.windows) do
   if c.t>=win[1] and c.t<win[2] then
    local b=shape(spec,c,i)
    w.phase='active'
    for _,a in ipairs(s.actors) do
     if inside(a,b) then hit(s,w,spec,c,i,a,(b.lo+b.hi)/2,c.move.damage) end
     if w.cast~=c then return end
    end
   end
  end
  for i,t in ipairs(c.move.launches) do if c.t==t then
   for j=1,3 do
    local x=c.origin+c.dir*38
    c.shots[#c.shots+1]={x=x,t=c.t,group=i,y=spec.floorY-72+(j-2)*35,dy=(j-2)*.49}
   end
   log(s,w,c.key..':launch',0,i)
  end end
  for i=#c.shots,1,-1 do
   local p=c.shots[i];local age=c.t-p.t
   p.x=p.x+c.dir*352/60;p.y=p.y+p.dy
   if age>=c.move.ttl or p.x<-25 or p.x>985 then table.remove(c.shots,i)
   else
    for _,a in ipairs(s.actors) do
     if a.hp>0 and math.abs(a.x-p.x)<21 and a.y>=p.y-14 and a.y-69<=p.y+14 then
      hit(s,w,spec,c,p.group,a,p.x,c.move.damage)
      if w.cast~=c then return end
     end
    end
   end
  end
  if c.t>=c.move.total then
   w.cast=nil;w.phase='available';w.rest=spec.restTicks
   if w.stage=='prime' then w.normal=w.normal+1 end
  end
 end
 local function domeReady(w,spec)
  return w.wave and w.wave.t>=spec.dome.opens and w.wave.t<spec.dome.expires
 end
 local function aboveDome(a,spec)
  return a.y-72<spec.floorY-spec.dome.safeHeight
 end
 local function nearestDome(a,spec)
  local index,distance=1,math.huge
  for i,x in ipairs(spec.dome.x) do
   local dx=math.abs(a.x-x)
   if dx<distance then index,distance=i,dx end
  end
  return index
 end
 local function shielded(a,w,spec)
  if not domeReady(w,spec) or a.hp<=0 or a.y>spec.floorY+5 then return false end
  if aboveDome(a,spec) then return false end
  for _,x in ipairs(spec.dome.x) do if math.abs(a.x-x)+8<=spec.dome.safeHalf then return true end end
  return false
 end
 local function waves(s,w,spec)
  local wave=w.wave
  wave.t=wave.t+1
  local config=spec.moves.WP17
  local t=wave.t-spec.moves.WP16.total
  if t==0 then log(s,w,'WP17') end
  w.phase=t<0 and 'protection' or t>=config.recovery and 'recovery' or 'tell'
  for group,window in ipairs(config.windows) do
   if t>=window[1] and t<window[2] then
    w.phase='active'
    if t==window[1] then
     local final=group==#config.windows
     local n=final and spec.dome.impact or config.damage
     if final then w.domeResult={} end
     wave.id='WP17'
     for _,a in ipairs(s.actors) do if a.hp>0 then
      local protected,damage=shielded(a,w,spec),0
      if protected then ownLog(owner(s,a),w,'WP17:protected',a.id,group)
      else damage=hit(s,w,spec,wave,group,a,w.primary.x,n) or 0 end
      if w.wave~=wave then return end
      if final then w.domeResult[a]={protected=protected,damage=damage} end
     end end
    end
   end
  end
  if wave.t>=spec.dome.expires then phase(s,w,spec,'weak','WP18') end
 end
 local function update(s,w,spec)
  w.clock=w.clock+1;w.stageTick=w.stageTick+1
  local stage=w.stage
  if stage=='expose' then
   if w.stageTick>=spec.moves.WP05.total then phase(s,w,spec,'defense','WP06') end
  elseif stage=='defense' then
   local result=D.step(s,w,spec)
   if result then phase(s,w,spec,result,result=='rebirth' and 'WP13' or 'WP06:failed') end
  elseif stage=='rebirth' then
   if w.stageTick>=spec.moves.WP13.total then phase(s,w,spec,'prime');w.index=1 end
  elseif stage=='shelter' then waves(s,w,spec)
  elseif stage=='weak' then
   if w.stageTick>=spec.moves.WP18.total then phase(s,w,spec,'prime') end
  elseif stage=='dark' or stage=='prime' then
   if w.cast then runCast(s,w,spec,w.cast);return end
   w.rest=w.rest-1
   if w.rest>0 then return end
   if stage=='prime' and w.normal>=spec.dome.normalBetween and w.clock>=w.lastDome+spec.dome.repeatAfter then
    phase(s,w,spec,'shelter','WP16');return
   end
   local steps=spec.order[stage=='dark' and 1 or 2]
   start(s,w,spec,steps[w.index]);w.index=w.index%#steps+1
  end
 end
 function controller.prepare(s,w)
  for _,a in ipairs(s.actors) do w.actorX[a]=a.x end
 end
 function controller.finish(s,w,spec,dt)
  w.remainder=w.remainder+math.min(dt,1/30)*60
  while w.remainder>=1-1e-8 and w.primary.hp>0 do w.remainder=w.remainder-1;update(s,w,spec) end
  if not s.parties or w.primary.hp<=0 then return end
  for _,a in ipairs(s.actors) do if a.hp>0 then return end end
  D.clear(s,w);w.cast=nil;w.wave=nil;w.rechallenge=true;targetable(w,false)
 end
 function controller.afterStep(s,w,spec)
  if w.stage=='defense' then D.collide(s,w,spec,w.actorX) end
 end
 local function warnings(spec,c)
  local out={}
  if not c or c.t>=c.move.recovery then return out end
  for i,win in ipairs(c.move.windows) do
   local lead=c.key=='WP01_PRIME' and i==2 and 108 or 0
   if c.t>=lead and c.t<win[2] then
    out[#out+1]={b=shape(spec,c,i),at=win[1]}
   end
  end
  return out
 end
 function C.aiAvoidTarget(s,a)
  local w,spec=C.currentWeeklyBoss(s)
  if w and spec.controller=='apep' then
   if w.stage=='shelter' then
    if a.y<=spec.floorY-65 then return spec.center end
    return spec.dome.x[nearestDome(a,spec)]
   elseif w.stage=='defense' then D.ai(s,w,a) end
   for _,warn in ipairs(warnings(spec,w.cast)) do
    local b=warn.b
    if warn.at-w.cast.t<=32 and inside(a,b) then
     local l,r=b.lo-23,b.hi+23
     if l>=20 and (r>940 or a.x-l<r-a.x) then return l end
     if r<=940 then return r end
    end
   end
  end
  if previousAvoid then return previousAvoid(s,a) end
 end
 local function paintHeart(x,y,scale,rect)
  local function draw(dx,dy,w,h,c) rect(x+dx*scale,y+dy*scale,w*scale,h*scale,c) end
  -- Dark sepals separate the pale core from the green organisms on either side.
  local rim,leaf,vein='#284944','#5b9e80','#9dd29a'
  draw(-24,-7,48,7,rim);draw(-18,-13,36,7,leaf)
  draw(-31,-30,9,17,rim);draw(-24,-24,12,16,rim)
  draw(22,-30,9,17,rim);draw(12,-24,12,16,rim)
  draw(-29,-28,6,13,vein);draw(23,-28,6,13,vein)
  draw(-23,-21,12,10,leaf);draw(11,-21,12,10,leaf)
  draw(-16,-46,32,28,rim);draw(-12,-55,24,38,rim);draw(-7,-63,14,51,rim)
  draw(-3,-69,6,7,rim);draw(-13,-44,26,24,'#afc67b')
  draw(-9,-53,18,33,'#d9d790');draw(-4,-61,8,40,'#f4e6a3')
  draw(-3,-50,6,21,'#fff8cc');draw(-8,-44,16,7,'#fff8cc')
  draw(-12,-19,24,6,leaf);draw(-6,-15,12,7,vein)
 end
 -- Key poses from the order-53 (form 1, head right) and order-54 (form 3, facing the viewer) sheets,
 -- evidence/apep-weekly-pose-audit.json. Each pose stands on its lowest pixel at its form's scale
 -- (spec.darkScale, spec.primeScale); form 1 is anchored at its body's mass centre, form 3 on its root
 -- disc. The second value mirrors form 3's strike (drawn leaning right) toward the side it hits.
 local function held(c)
  -- Hold the last attack pose for 30 ticks of RECOVERY, then return to the idle.
  local m=c.move
  if c.t<m.recovery then return c.t end
  if c.t-m.recovery<30 then return m.recovery-1 end
 end
 local function strikes(windows,t,wind,rest)
  -- Wind up for 30 ticks before each window and keep the strike for 30 ticks from its start.
  for i,win in ipairs(windows) do
   if t<win[1] then return t>=win[1]-30 and wind or rest end
   if t<win[1]+30 then return 'strike',i end
  end
  return rest
 end
 local function darkPose(c,stage)
  if stage=='expose' then return 'dark-lie' end
  local t=c and held(c)
  if not t then return 'dark-crawl' end
  local id=c.id
  if id=='WP01' then
   -- Rear up and gather (lock t36), then the long body sweeps forward over [84,96).
   return t<36 and 'dark-threat' or t<84 and 'dark-charge' or 'dark-sweep'
  elseif id=='WP02' then
   -- Four forelimb blows: the limb is raised before each window and slams on it.
   local pose=strikes(c.move.windows,t,'dark-raise','dark-charge')
   return pose=='strike' and 'dark-slam' or pose
  elseif id=='WP03' then
   -- Dive (untargetable and hidden from t48), resurface at the target at t150, rise over the first
   -- window there and sweep forward over the second.
   return t<150 and 'dark-dive' or t<192 and 'dark-surface' or t<216 and 'dark-threat' or 'dark-sweep'
  elseif id=='WP04' then
   -- Threaten until the lock, then press the limbs into the ground for the four eruptions.
   return t<60 and 'dark-threat' or 'dark-charge'
  end
  return 'dark-crawl'
 end
 local function primePose(c,stage,t,spec,w)
  if stage=='rebirth' then return t<180 and 'prime-revive' or 'prime-ready' end
  if stage=='weak' then
   -- WP18: slump, lie fallen while exposed, slump again while rising.
   return t>=spec.dome.exposureStart and t<spec.moves.WP18.recovery and 'prime-fall' or 'prime-slump'
  end
  if stage=='shelter' then
   -- WP16 wraps the domes; WP17 presses the aftershock waves into the floor.
   return w.wave.t<spec.moves.WP16.total and 'prime-wrap' or 'prime-sink'
  end
  local ct=c and held(c)
  if not ct then return 'prime-ready' end
  local id=c.id
  if id=='WP14' then
   -- Spread the fins until the first volley (t90), then stretch while the light rain flies.
   return ct<90 and 'prime-spread' or 'prime-reach'
  elseif id=='WP15' then
   -- Three strikes from the sky: reach up before each, strike toward its point.
   local pose,i=strikes(c.move.windows,ct,'prime-reach','prime-spread')
   if pose=='strike' then return 'prime-strike',c.points[i]<w.primary.x end
   return pose
  elseif id=='WP01' or id=='WP02' then
   -- The reused sweep and forelimb blows strike forward along c.dir.
   local pose=strikes(c.move.windows,ct,'prime-reach','prime-spread')
   if pose=='strike' then return 'prime-strike',c.dir<0 end
   return pose
  elseif id=='WP03' then
   if ct<150 then return 'prime-sink' elseif ct<192 then return 'prime-revive' elseif ct<216 then return 'prime-spread' end
   return 'prime-strike',c.dir<0
  elseif id=='WP04' then
   return ct<60 and 'prime-spread' or 'prime-sink'
  end
  return 'prime-ready'
 end
 function controller.observe(f,s,w,spec,mode,profile)
  local b,e,c,stage=f.weeklyBoss,w.primary,w.cast,w.stage
  local labels={expose='心の露出',defense='オアシスの心を守る',failed='防衛失敗',rebirth='原初の蘇生',shelter='蘇生の保護',weak='余波後の脱力'}
  local ids={expose='WP05',defense='WP06',rebirth='WP13',shelter='WP16',weak='WP18'}
  b.x,b.y,b.apepStage=e.x,e.y,stage
  b.move=c and c.id or ids[stage];b.moveTick=c and c.t or w.stageTick
  b.formName=stage=='dark' and '暗色' or (stage=='prime' or stage=='shelter' or stage=='weak') and '緑の守護者' or nil
  b.damageable=e.hp>0 and not e.invulnerable and not e.underground
  b.label=c and c.move.title or labels[stage] or '構え'
  if stage~='defense' and stage~='failed' then
   b.phaseHp={{name='前半',max=spec.darkHp,hp=math.max(0,e.hp-spec.primeHp)},
    {name='後半',max=spec.primeHp,hp=math.min(e.hp,spec.primeHp)}}
  end
  local v={defense=stage=='defense' or stage=='failed',failed=stage=='failed',
    progress=stage=='failed' and 0 or nil,max=spec.defense.max}
  v.finalPulse=w.domeResult and w.domeResult[player(s)]
  b.apep=v
  if stage=='shelter' then
   local t=w.wave.t
   b.moveTick=t
   if t>=spec.moves.WP16.total then b.move='WP17';b.label='終末の余波' end
   v.domes={}
   local open,active=domeReady(w,spec),player(s)
   for _,x in ipairs(spec.dome.x) do v.domes[#v.domes+1]={x=x,open=open} end
   v.protected=shielded(active,w,spec)
   if active.hp>0 then v.domeCue={index=nearestDome(active,spec),needsGround=aboveDome(active,spec)} end
   v.domeTime=spec.dome.expires-t
   local windows=spec.moves.WP17.windows
   for group,window in ipairs(windows) do
    local hit=spec.moves.WP16.total+window[1]
    if hit>t then v.nextPulse=hit-t;v.nextPulseFinal=group==#windows;break end
   end
  elseif stage=='weak' and w.stageTick>=spec.dome.exposureStart and w.stageTick<spec.moves.WP18.recovery then
   v.exposure=spec.moves.WP18.recovery-w.stageTick
  end
  if e.hp<=0 then return end
  local backdrop={draws={},rectIndex=f.rectIndex,rectBatches=f.rectBatches}
  local draws=backdrop.draws
  local function rect(x,y,width,height,color,opacity)
   if width>0 then draws[#draws+1]={kind='rect',x=x-s.camera,y=y,w=width,h=height,color=color,opacity=opacity} end
  end
  local function label(x,y,value,color)
   draws[#draws+1]={kind='text',x=x-s.camera,y=y,text=value,color=color,size=15}
  end
  local function line(x1,y1,x2,y2,color,size)
   local n=math.max(1,math.ceil(math.max(math.abs(x2-x1),math.abs(y2-y1))/8))
   for i=0,n do rect(x1+(x2-x1)*i/n,y1+(y2-y1)*i/n,size,size,color) end
  end
  local y=spec.floorY
  local function frame(x,top,width,height)
   rect(x,top,width,3,strike);rect(x,top+height-3,width,3,strike)
   rect(x,top,3,height,strike);rect(x+width-3,top,3,height,strike)
  end
  if stage=='dark' or stage=='expose' and w.stageTick<52 then
   if not e.underground or stage=='expose' then
    local name=darkPose(c,stage)
    local art=C.apepWeeklyArt[name]
    local h=art.box[4]*spec.darkScale
    if stage=='expose' then h=h*math.max(31,spec.artHeight-w.stageTick*3)/spec.artHeight
    elseif not c then h=h+math.floor(2*math.sin(w.clock/20)+.5) end
    b.pose=name
    -- The form-1 sheet faces right.
    C.drawFieldDisplayArt(backdrop,art,e.x-s.camera,y,h,mode,profile,e.dir<0)
   end
  elseif stage=='prime' or stage=='shelter' or stage=='weak' or stage=='rebirth' and w.stageTick>=60 then
   if not e.underground or stage=='rebirth' then
    local name,mirror=primePose(c,stage,w.stageTick,spec,w)
    local art=C.apepWeeklyArt[name]
    local h=art.box[4]*spec.primeScale
    if stage=='rebirth' then h=h*math.min(1,(64+w.stageTick)/248)
    elseif stage=='prime' and not c then h=h+math.floor(2*math.sin(w.clock/20)) end
    b.pose=name
    C.drawFieldDisplayArt(backdrop,art,e.x-s.camera,y,h,mode,profile,mirror or false)
    if name=='prime-strike' and c and c.id~='WP15' then
     -- The strike's fins end about 105 px ahead; while a band is active a vine carries them on
     -- to its far end, in the strike pose's own greens.
     for i,win in ipairs(c.move.windows) do if c.t>=win[1] and c.t<win[2] then
      local band,vine,d=shape(spec,c,i),spec.primeVine,mirror and -1 or 1
      local x1,y1=e.x+d*vine.tip[1],y-vine.tip[2]
      -- Heroes stand inside x 20..940; a band past the screen edge ends the vine there.
      local x2=clamp(d>0 and band.hi or band.lo,20,940)
      local y2=band.y-band.h/2
      b.apepVine={x1=x1,y1=y1,x2=x2,y2=y2}
      local n=math.max(1,math.ceil(math.abs(x2-x1)/6))
      for pass=1,2 do for k=0,n do
       local u=k/n
       -- A slight arch over the band, thinning toward the end.
       local px,py=x1+(x2-x1)*u,y1+(y2-y1)*u-math.sin(math.pi*u)*18
       local r=math.floor(7-3*u+.5)
       if pass==1 then rect(px-r-1,py-r-1,2*r+2,2*r+2,vine.outline)
       else
        rect(px-r,py-r,2*r,2*r,vine.stem);rect(px-r,py-r,2*r,1,vine.vein)
        if k%5==3 then
         local side=(k%10==3) and -1 or 1
         rect(px-6,py+side*(r+1)-(side<0 and 7 or 0),13,7,vine.outline)
         rect(px-5,py+side*(r+2)-(side<0 and 6 or 0),11,5,vine.leaf)
        end
       end
      end end
     end end
    end
   end
  end
  if v.defense or stage=='expose' and w.stageTick>=48 or stage=='rebirth' then
   paintHeart(spec.center,y,stage=='failed' and .62 or 1,rect)
   if v.defense then
    local progress=w.defense and w.defense.progress or 0
    rect(spec.center-29,y-84,58,8,'#233d3a')
    rect(spec.center-27,y-82,54,4,'#55564a')
    rect(spec.center-27,y-82,math.floor(54*progress/spec.defense.max),4,'#f3df8e')
   end
   if stage~='rebirth' then label(spec.center,y-90,'オアシスの心',mint) end
  end
  if #draws>0 then
   table.move(f.draws,1,#f.draws,#draws+1,draws)
   f.draws=draws
  end
  draws=f.draws
  D.draw(s,w,spec,v,mode,profile,rect,label,line,f)
  b.warnings={}
  for _,hint in ipairs(warnings(spec,c)) do
   local a=hint.b;local on=hint.at<=c.t
   rect(a.lo,a.y-5,a.hi-a.lo,5,on and mint or gold)
   rect(a.lo,a.y-a.h,3,a.h,shadow);rect(a.hi-3,a.y-a.h,3,a.h,shadow)
   -- inside() accepts feet up to 5 px below the band line; that strip is above the floor only on a platform.
   if on then rect((a.lo+a.hi)/2-8,a.y-a.h,16,a.h,stage=='dark' and '#b7a786' or mint,.70);frame(a.lo,a.y-a.h,a.hi-a.lo,a.h+(a.y<y and 5 or 0)) end
   b.warnings[#b.warnings+1]={lo=a.lo,hi=a.hi,y=a.y,h=a.h,at=hint.at}
  end
  if c and c.id=='WP14' and c.move and c.move.launches then
   for _,at in ipairs(c.move.launches) do
    if c.t<at and at-c.t<=36 then
     for step=1,9 do
      local rx=e.x+e.dir*(step*34)
      if rx>=20 and rx<=940 then rect(rx-5,y-58,10,3,mint,.68) end
     end
     break
    end
   end
  end
  if c then for _,p in ipairs(c.shots) do
   -- Body overlap test: |dx|<21 less the 8 px body half width, and 14 px above/below.
   rect(p.x-13,p.y-14,26,28,strike,.42)
   rect(p.x-10,p.y-4,16,7,mint);rect(p.x-3,p.y-8,8,16,gold)
  end end
  if w.wave and w.wave.t>=spec.dome.show then
   local rule=spec.dome
   for _,x in ipairs(rule.x) do
    if domeReady(w,spec) then
     for i=0,22 do
      local angle=math.pi*i/22
      rect(x+math.cos(angle)*rule.shellHalf-4,y-math.sin(angle)*rule.shellHeight-5,8,7,mint)
     end
     rect(x-rule.safeHalf,y-5,2*rule.safeHalf,4,gold)
     rect(x-rule.safeHalf,y-rule.safeHeight,3,rule.safeHeight,mint,.65)
     rect(x+rule.safeHalf-3,y-rule.safeHeight,3,rule.safeHeight,mint,.65)
    else paintHeart(x,y,.36,rect) end
   end
   local t,pulse=w.wave.t-spec.moves.WP16.total,false
   for _,window in ipairs(spec.moves.WP17.windows) do if t==window[1] then pulse=true end end
   if pulse then
    -- Only the first tick of each window tests the pulse. Outline the whole reachable
    -- area (hero x20-940 with an 8 px body) and leave each dome box open.
    local top=y-rule.safeHeight
    rect(12,0,936,3,strike);rect(12,0,3,y,strike);rect(945,0,3,y,strike)
    local edge=12
    for _,x in ipairs(rule.x) do
     rect(edge,y-3,x-rule.safeHalf-edge,3,strike)
     rect(x-rule.safeHalf-3,top-3,3,rule.safeHeight+3,strike);rect(x+rule.safeHalf,top-3,3,rule.safeHeight+3,strike)
     rect(x-rule.safeHalf-3,top-3,2*rule.safeHalf+6,3,strike)
     edge=x+rule.safeHalf
    end
    rect(edge,y-3,948-edge,3,strike)
    local left=15
    for _,x in ipairs(rule.x) do
     rect(left,y-46,x-rule.safeHalf-left,7,gold);rect(left,y-37,x-rule.safeHalf-left,4,mint)
     left=x+rule.safeHalf
    end
    rect(left,y-46,945-left,7,gold);rect(left,y-37,945-left,4,mint)
   end
  end
 end
 -- The comparison page starts this scene in a fresh lab session.
 local previousAction=C.action
 function C.action(s,key)
  if key~='boss_apep_defense' then return previousAction(s,key) end
  if s.story and s.story.active then return end
  C.action(s,'story_start')
  C.enterStoryNode(s,'apep-oasis-heart-arena')
  local slot,spec=C.currentWeeklyBoss(s)
  slot.primary.hp=spec.primeHp
  phase(s,slot,spec,'defense','WP06')
  for i=1,spec.defense.first+55 do C.step(s,1/60,{}) end
 end
 return controller
end
