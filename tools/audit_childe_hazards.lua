-- Exercise the move's own contact functions. Arrow edges are independently
-- probed against eight inside/outside actor positions, including the tail.
return function(core,controller,spec,key,dir,variant)
 local C=setmetatable({drawTallerHumanArt=function() end,combatEvent=function(s) s.events[#s.events+1]={} end,
  damageActor=function() return 0 end},{__index=core})
 local mod=controller(C)
 local function lookup(fn,name)
  for i=1,100 do local n,v=debug.getupvalue(fn,i)
   if n==name then return v,i end
   if not n then break end
  end
  error('Missing contact probe '..name)
 end
 local phase=lookup(mod.finish,'phaseTick')
 local start=lookup(lookup(phase,'choose'),'start')
 local wave=lookup(phase,'wave')
 local contains,at=lookup(wave,'contains')
 local hits,arrowProbing,arrowHit
 debug.setupvalue(wave,at,function(z,a)
  hits[#hits+1]={z.lo,z.y-z.height,z.hi-z.lo,z.height}
  assert(contains(z,{hp=1,x=z.lo-8.99,y=z.y}) and not contains(z,{hp=1,x=z.lo-9.01,y=z.y}))
  assert(contains(z,{hp=1,x=z.lo,y=z.y+4.99}) and not contains(z,{hp=1,x=z.lo,y=z.y+5.01}))
  return contains(z,a)
 end)
 local arrows,ai=lookup(phase,'moveArrows')
 local hurt,hi=lookup(arrows,'hurt')
 debug.setupvalue(arrows,hi,function(...)
  if arrowProbing then arrowHit=true;return end
  return hurt(...)
 end)
 debug.setupvalue(phase,ai,function(s,w,c,t)
  for _,p in ipairs(c.arrows) do
   if t<p.endTick and p.x>=0 and p.x<=960 then
    local x2=p.x+c.dir*p.speed
    local left,right=math.min(p.x,x2)-p.radius,math.max(p.x,x2)+p.radius
    local top,bottom=p.y-p.radius,p.y+p.radius
    hits[#hits+1]={left,top,right-left,bottom-top}
    arrowProbing=true
    for _,q in ipairs({{left-8.99,p.y+40,true},{left-9.01,p.y+40,false},
     {right+8.99,p.y+40,true},{right+9.01,p.y+40,false},
     {p.x,top+8.01,true},{p.x,top+7.99,false},{p.x,bottom+81.99,true},{p.x,bottom+82.01,false}}) do
     local cp={};for k,v in pairs(p)do cp[k]=v end
     arrowHit=false
     arrows({actors={{hp=1,x=q[1],y=q[2]}}},w,{arrows={cp},dir=c.dir,id=c.id,move=c.move},t)
     assert(arrowHit==q[3],key..' arrow edge '..t)
    end
    arrowProbing=false
   end
  end
  return arrows(s,w,c,t)
 end)
 local a={id=1,hp=100,x=480+dir*(variant=='close' and 34 or 105),y=480,ground=true}
 local s={actors={a},platforms={},enemies={},active=1,t=0,camera=0,events={}}
 local w={primary={id=2,hp=100,maxhp=100,level=90}}
 mod.spawn(s,w,spec)
 local form=key=='WC12' and 3 or tonumber(key:sub(3))>=7 and 2 or 1
 w.form=form;w.primary.x,w.primary.dir=480,dir
 if key=='WC02' or key=='WC05' then w.marks[s]='hydro' elseif key=='WC10' then w.marks[s]='electro' end
 start(s,w,spec,key,a,w.marks[s] and s);local c=w.cast
 return function(t)
  s.t=t/60;hits={}
  if variant=='counter' and t==60 then c.counter=true end
  if variant=='clean' and t==55 then w.marks[s]=nil end
  if t>0 then mod.finish(s,w,spec,1/60) end
  if t>=c.total then return end
  local f={draws={},weeklyBoss={}}
  mod.observe(f,s,w,spec,'sprite','h48c32')
  local draw,warnings={},{}
  for _,d in ipairs(f.draws) do
   if d.color=='#ed956e' or d.color=='#fa8d72' or d.color=='#2378bc' then
    draw[#draw+1]={d.x+s.camera,d.y,d.w,d.h}
   elseif d.color=='#ffe5ac' or d.color=='#f9deb2' then warnings[#warnings+1]=d.x end
  end
  return hits,draw,warnings,c.total
 end
end
