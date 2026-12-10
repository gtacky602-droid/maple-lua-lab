-- Probe the genuine point predicate at each submitted box. Bypass consumption
-- of per-actor damage so the oracle receives every live box in every window.
return function(core,factory,spec,key,dir,variant,packed)
 local C=setmetatable({drawTallerHumanArt=function()end,combatEvent=function(s)s.events[#s.events+1]={} end,
  enemyResistance=function()return 0 end,enemyHitDamage=function()return 1,false end,combatNumber=function()end,
  afterElementHit=function()end,damageActor=function()return 0 end},{__index=core})
 local mod=factory(C)
 local function up(fn,name)
  for i=1,100 do local n,v=debug.getupvalue(fn,i);if n==name then return v,i end;if not n then break end end
  error('Knave probe upvalue '..name)
 end
 local upd=up(mod.finish,packed and 'bb' or 'update')
 local tick=up(upd,packed and 'aI' or 'tickCast')
 local begin=up(upd,packed and 'az' or 'start')
 local strike,slot=up(tick,packed and 'aH' or 'strike')
 local inside=up(strike,packed and 'aY' or 'inside')
 local hits
 debug.setupvalue(tick,slot,function(s,w,spec,c,boxes)
  for _,b in ipairs(boxes) do
   local top,base=b.y-b.height,b.y+5
   local function probe(x,y)return inside({hp=1,x=x,y=y+38},b) end
   assert(probe(b.lo+.01,top+.01) and probe(b.hi-.01,base-.01))
   assert(not probe(b.lo-.01,top+.01) and not probe(b.hi+.01,base-.01)
      and not probe(b.lo+.01,top-.01) and not probe(b.hi-.01,base+.01))
   hits[#hits+1]={b.lo,top,b.hi-b.lo,base-top}
  end
 end)
 local a={id=1,hp=140,maxhp=140,x=480+dir*107,y=spec.floorY,ground=true}
 local s={t=0,active=1,actors={a},events={},camera=0,hits=0,damage=0}
 local w={primary={id=2,x=480,y=spec.floorY,hp=spec.hp,maxhp=spec.hp}}
 mod.spawn(s,w,spec);w.primary.x=480
 if tonumber(key:sub(3))>=12 then w.form=2 end
 if variant=='cross' then w.glyph='cross' end
 begin(s,w,spec,key)
 return function(t)
  hits={};s.t=t/60
  if t>0 then mod.finish(s,w,spec,1/60) end
  local c=w.cast
  if not c then return end
  if variant=='interrupted' and c.key=='WK15' and c.t==96 then
   local feather={};w.actors[a].feather=feather
   local cast={id=1,key='normal',knaveOrder={actor=a,enemyCast=c,feather=feather}}
   cast.knaveOrder.cast=cast;w.primary.onCastContact(s,cast,nil,1,'#fff','physical')
   c=w.cast;assert(c.key=='WK17')
  end
  local f={draws={},weeklyBoss={}};mod.observe(f,s,w,spec,'sprite','h48c32')
  local draw,warnings={},{}
  for _,d in ipairs(f.draws) do
   local danger=d.color=='#773447' and d.opacity==.48 or d.color=='#ff6575' and d.opacity==1
   local shot=(d.color=='#671e39' and d.w==34 and d.h==14) or
      (d.color=='#ff6575' and d.w==22 and d.h==20) or (d.color=='#ffe5dc' and d.w==8 and d.h==8)
   if danger or shot then draw[#draw+1]={d.x,d.y,d.w,d.h} end
   if d.color=='#ff6575' and d.opacity==.62 or d.color=='#ffe5dc' and d.opacity==.72 then warnings[#warnings+1]=d.x end
  end
  -- The top edge is white during impact and uses the size of its own band.
  for _,z in ipairs(f.weeklyBoss.knave.warnings) do
   if c.t>=z.at then
    for _,d in ipairs(f.draws) do if d.color=='#ffe5dc' and d.x==z.lo and d.y==z.y-z.height and d.h==3 and d.w==z.hi-z.lo then
     draw[#draw+1]={d.x,d.y,d.w,d.h};break end end
   end
  end
  return hits,draw,warnings,c.move.total,c.key,w.form,w.phase,w.actors[a] and w.actors[a].debt or 0
 end
end
