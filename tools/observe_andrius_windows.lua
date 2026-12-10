-- Test-only observers of the original wolf, standard sword reach and real pulses.
return function(C,s)
 local stats={moves={},pulses={},frameCues={},ticks=0}
 local function add(t,k,n)t[k]=(t[k] or 0)+(n or 1) end
 local function group(t,k) t[k]=t[k] or {};return t[k] end
 local function wolf()local w=C.currentWeeklyBoss(s);return w,w and w.primary end
 local function move(w)return w and w.cast and w.cast.move.id or 'entry' end
 local function targetable(e)return e and e.hp>0 and not e.invulnerable and C.canTargetEnemy(e) end
 local step=C.step
 C.step=function(state,dt,input)
  local w,e=wolf()
  if w and e then
   local m=group(stats.moves,move(w));add(m,'frames');add(stats,'ticks')
   if targetable(e) then add(m,'targetable') else add(m,'blocked') end
   for i,a in ipairs(s.actors) do
    local key=tostring(i)
    if a.hp>0 then
     add(m,'alive'..key)
     if s.active==i then add(m,'manual'..key) end
     if a.inv>0 then add(m,'playerInv'..key) end
     if a.lock>0 then add(m,'locked'..key) end
     if i==1 and targetable(e) and C.castReachesFieldPart({x=a.x,y=a.y,dir=a.dir,range=125},e) then
      add(m,'swordReach')
     end
    end
   end
   if input.attack then add(m,'heldAttack') end
  end
  return step(state,dt,input)
 end
 local frame=C.frame
 C.frame=function(...)
  local f=frame(...)
  local w,e=wolf()
  if w and e and f.weeklyBoss then
   local row=group(stats.frameCues,move(w))
   add(row,'samples')
   if f.weeklyBoss.recovery then add(row,'recovery') end
   for _,d in ipairs(f.draws) do
    if d.kind=='rect' and d.color=='#74ddff' and d.y>=472 and d.y<=478 then add(row,'visibleGroundCue');break end
   end
  end
  return f
 end
 local function wrap(old)
    local function observed(state,cast)
     local w,e=wolf()
     if not w or not e then return old(state,cast) end
     local alive=targetable(e);local before=e.hp;local oldSeq=state.seq
     local result=old(state,cast)
     local g=group(stats.pulses,tostring(cast.id)..'/'..tostring(cast.key))
     add(g,'pulses')
     local immune=false
     for j=#state.events,1,-1 do
      local evt=state.events[j];if evt.seq<=oldSeq then break end
      if evt.target==e.id and string.sub(evt.kind,1,7)=='immune:' then immune=true end
     end
     if before>e.hp then add(g,'damage');add(g,'hpLost',before-e.hp)
     elseif not alive then add(g,'untargetable')
     elseif immune then add(g,'immune')
     else add(g,'noContact') end
     return result
    end
    return observed
 end
 C.resolveCast=wrap(C.resolveCast)
 local visited={}
 local hooked=0
 local function walk(fn)
  if visited[fn] then return end
  visited[fn]=true
  for i=1,100 do
   local key,old=debug.getupvalue(fn,i)
   if not key then break end
   if key=='pulse' and not visited[old] then
    local observed=wrap(old);debug.setupvalue(fn,i,observed);visited[observed]=true;hooked=hooked+1
   elseif type(old)=='function' then walk(old) end
  end
 end
 walk(step);walk(C.attack)
 assert(hooked>0,'no core pulse reached')
 return stats
end
