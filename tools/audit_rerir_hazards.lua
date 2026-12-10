-- Capture contact calls on a living probe and the submitted hazard layer separately.
return function(C,G,maker,renderer,spec,key,variant,dir)
 local ctx=setmetatable({combatEvent=function(s) s.events[#s.events+1]={} end,
  drawFieldDisplayArt=function() end,drawBossPose=function() end,
  damageActor=function() return 0 end},{__index=C})
 local hit,ink
 local geo=setmetatable({}, {__index=G})
 local function shape(z)
  if z.kind=='rect' then return {'r',z.left,z.top,z.right,z.bottom} end
  return {'c',z.x+z.direction*z.u0*z.unit,z.y-z.v0*z.unit,
   z.x+z.direction*z.u1*z.unit,z.y-z.v1*z.unit,z.radius*z.unit,z.left,z.top,z.right,z.bottom}
 end
 geo.bodyContact=function(z)
  hit[#hit+1]=shape(z)
  return false
 end
 geo.boltContact=function(x,y,nx,ny,r)
  hit[#hit+1]={'c',x,y,nx,ny,r}
  return false
 end
 local moves=maker(ctx,geo)
 local view=renderer(ctx,geo,moves)
 local side=dir*80
 local a={id=1,x=480+side,y=spec.arena.floor,hp=140}
 local s={active=1,actors={a},events={},camera=0,t=0}
 local b={x=480,y=a.y,hp=140,maxhp=140,id=2,dir=dir}
 local run={boss=b,spec=spec,rules=spec.modes[#spec.modes],serial=0,stage=tonumber(key:sub(3))<6 and 1 or 2,
  age=0,phase='cast',status='fighting',fog={attempt=1,ward=2}}
 local c=moves.begin(s,run,key,variant);run.cast=c
 local warning=false
 local observed={}
 local cues=moves.cues
 moves.cues=function(r,cast)
  local cuesForFrame=cues(r,cast)
  observed=cuesForFrame
  return cuesForFrame
 end
 geo.drawShape=function(rect,z,col,active,lock)
  G.drawShape(function(x,y,w,h,color,alpha,blend,angle)
   if active and blend then ink[#ink+1]={x,y,w,h} end
   rect(x,y,w,h,color,alpha,blend,angle)
  end,z,col,active,lock)
 end
 return function(t)
  c.t=t; s.t=t/60;run.age=t;hit={};ink={}
  moves.tick(s,run,c)
  local f={draws={},endgameRun={}}
  view(f,s,run,spec,'sprite','h48c32')
  -- The projectile painter submits the final two or four rectangles for each live shot.
  local count=0
  local styled=false
  for _,d in ipairs(f.draws) do
   if d.color=='#e687a7' or d.color=='#fff0ce' then ink[#ink+1]={d.x,d.y,d.w,d.h};styled=true end
  end
  for _,p in ipairs(c.shots) do count=count+(p.kind=='spike' and (styled and 0 or 2) or 4) end
  for i=#f.draws-count+1,#f.draws do
   local d=f.draws[i];ink[#ink+1]={d.x,d.y,d.w,d.h,d.rotation}
  end
  local sh=false
  for _,entry in ipairs(f.endgameRun.areas) do
   if entry.final and entry.active then sh=true end
  end
  local cue=#observed.rays>0 or #observed.areas>0 or observed.road~=nil
  return hit,ink,cue,sh,c.data.total_ticks
 end
end
