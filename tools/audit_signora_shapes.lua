return function(ctx,loadModule,up,s,a,b,spec,key,dir)
 local C=setmetatable({drawTallerHumanArt=function() end,signoraWeeklyArt=setmetatable({},{__index=function() return {profiles={legacy={height=112}}} end})},{__index=ctx})
 local mod=loadModule('weekly-signora')(C)
 local tick=up(mod.finish,'tick')
 local begin=up(tick,'start')
 local attack=up(tick,'attackTick')
 local projectileTick=up(attack,'projectileTick')
 local area=up(attack,'area')
 local standing=up(area,'standing')
 local function replace(fn,name,new)
  for i=1,100 do
   local n=debug.getupvalue(fn,i)
   if n==name then debug.setupvalue(fn,i,new);return end
   if not n then break end
  end
  error('Missing Signora upvalue '..name)
 end
 local frame
 replace(area,'standing',function(actor,shape)
  frame.hit[#frame.hit+1]={shape.lo,shape.y-shape.h,shape.hi-shape.lo,shape.h}
  assert(standing({x=shape.lo-9,y=shape.y,hp=1},shape))
  assert(not standing({x=shape.lo-10,y=shape.y,hp=1},shape))
  assert(not standing({x=shape.lo,y=shape.y-shape.h,hp=1},shape))
  return false
 end)
 local probing,contact=false,false
 replace(projectileTick,'damage',function() if probing then contact=true end end)
 -- Check each projectile's proposed world rectangle by sending edge and outside body
 -- positions through its actual point-of-contact comparisons, in its original clock.
 local function bolt(c,p)
  local x,y,r=p.drawX,p.drawY,p.radius
  local old=s.actors
  probing=true
  for _,q in ipairs({{x-r-9+.01,y+40,true},{x-r-9-.01,y+40,false},
                     {x+r+9-.01,y+40,true},{x+r+9+.01,y+40,false},
                     {x,y-r+8+.01,true},{x,y-r+8-.01,false},{x,y+r+76-.01,true},{x,y+r+76+.01,false}}) do
   s.actors={{x=q[1],y=q[2],hp=1}}
   contact=false
   projectileTick(s,{},spec,{t=c.t,move=c.move,projectiles={p}})
   assert(contact==q[3],'Signora projectile footprint changed on '..key..' tick '..c.t)
  end
  s.actors=old;probing=false
  return {x-r,y-r,2*r,2*r}
 end
 s.platforms={};s.enemies={b}
 local w={primary=b}
 mod.spawn(s,w,spec)
 b.x,b.dir=dir<0 and 650 or 310,dir
 w.stage=tonumber(key:sub(3,4))>=10 and 'pyro' or 'cryo'
 begin(s,w,spec,key)
 local cast=w.cast
 return function(t)
  s.t=t/60;w.clock=t;frame={hit={},damage={},warning={}}
  attack(s,w,spec,cast)
  for _,p in ipairs(cast.projectiles) do frame.hit[#frame.hit+1]=bolt(cast,p) end
  local f={weeklyBoss={},draws={}}
  mod.observe(f,s,w,spec,'rect','standard')
  -- The floor marker's dark 5px outline is shared by both states. Its actual
  -- inner color supplies the state. Include the entire visible backing.
  local previous
  for _,d in ipairs(f.draws) do
   local dst
   if d.kind=='rect' and d.h==3 and (d.color=='#ff875c' or d.color=='#ffecb1') then
    assert(previous and (previous.color=='#51394e' or previous.color=='#ff875c' or previous.color=='#ffe3a8'))
    if key=='WS07' or key=='WS14' then
     assert(previous.opacity==(d.color=='#ff875c' and .38 or .19))
    end
    dst=d.color=='#ff875c' and frame.damage or frame.warning
    dst[#dst+1]={previous.x,previous.y,previous.w,previous.h}
   elseif d.kind=='rect' and ((d.color=='#9bd9f3' or d.color=='#ff864d') and (d.h==10 or d.h==d.w and d.h>=34) or
      (d.color=='#e9faff' or d.color=='#fff0ad') and d.h==6 and key~='WS05') then
    frame.damage[#frame.damage+1]={d.x,d.y,d.w,d.h}
   elseif d.kind=='rect' and key=='WS14' and cast.twister and (d.color=='#f9a66a' or d.color=='#ec684d') then
    frame.damage[#frame.damage+1]={d.x,d.y,d.w,d.h}
   end
   previous=d
  end
  return t,frame.hit,frame.damage,frame.warning
 end,1,cast.move.total
end
