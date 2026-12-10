-- Host-only 60 Hz replay of weekly-gate.lua + weekly-gate-moves.lua for the
-- 16 remaining moves (WT02-07, WT09-12, WT14, WT16-20).
-- Real hit zones are captured directly from M.damage calls; active attack
-- drawings are captured from controller.observe '#ff7a5244' rects.
return function(C,loadModule)
 local function noop() end
 local frame
 local ctx=setmetatable({drawBossPose=noop,drawFieldDisplayArt=noop,combatEvent=noop,
  combatNumber=noop,coopContact=noop,bindFieldPartner=noop,clearWeeklySceneCasts=noop},{__index=C})
 ctx.damageActor=function() return 0 end

 local movesFactory=loadModule('weekly-gate-moves')
 local gateFactory=loadModule('weekly-gate')
 local function patchedMoves(c)
  local M=movesFactory(c)
  local origDamage=M.damage
  M.damage=function(s,w,spec,cast,zones,seen,amount,source,outcomes)
   if frame then
    for _,z in ipairs(zones) do
     local lo,hi=math.max(0,z.lo),math.min(960,z.hi)
     local top,bot=math.max(0,z.y-z.h),math.min(540,z.y+5)
     if hi>lo and bot>top then
      frame.hit[#frame.hit+1]={lo,top,hi-lo,bot-top}
     end
    end
   end
   return origDamage(s,w,spec,cast,zones,seen,amount,source,outcomes)
  end
  return M
 end
 local gate=gateFactory(ctx,patchedMoves(ctx))

 local function copy(t)
  if type(t)~='table' then return t end
  local r={}
  for k,v in pairs(t) do r[k]=copy(v) end
  return r
 end

 return function(spec0,moveId,x,stage)
  local spec=copy(spec0)
  local a={hp=100,maxhp=100,id=1,x=x,y=spec.floorY,ground=true,dir=1}
  local b={x=spec.center,y=spec.floorY,id=spec.entity,hp=spec.hp,maxhp=spec.hp}
  local s={t=0,active=1,camera=0,actors={a},events={},enemies={},platforms={{x=0,y=spec.floorY,w=960}}}
  local w={primary=b,phase='available'}
  gate.spawn(s,w,spec)
  gate.attach(s,w,spec)
  w.rest=0
  if stage=='queen' then
   w.stage='queen';w.king.hp=math.floor(spec.pieceKingHp*.25)
   w.queen.hp=spec.pieceQueenHp;w.queen.x=spec.center
  elseif stage=='royal' then
   w.stage='royal';w.king.hp=spec.kingHp;w.queen.hp=spec.queenHp
   w.king.x=spec.board.left+spec.board.unit*2.9
   w.queen.x=spec.board.left+spec.board.unit*6.8
  else
   w.stage='king';w.king.hp=spec.pieceKingHp;w.king.x=spec.center
  end
  local launchKey=moveId
  if moveId=='WT04' then launchKey='WT03'
  elseif moveId=='WT20' then launchKey='WT16' end
  if launchKey=='WT03' then
   w.pawnsDone=false;w.kingOrder={'WT03'}
  elseif launchKey=='WT05' then
   w.pawnsDone=true;w.kingOrder={'WT05'}
  elseif stage=='queen' then
   spec.queenOrder={launchKey}
  elseif stage=='royal' then
   spec.royalOrder={launchKey}
   if launchKey=='WT19' then w.queen.hp=0 end
  else
   w.pawnsDone=true;spec.kingOrder={launchKey}
  end
  spec.kingOrder=launchKey=='WT03' and {'WT03'} or (stage=='king' and {launchKey} or spec.kingOrder)
  w.index=1
  -- Force immediate cast start on first finish tick
  local castStarted=false
  return function(n)
   frame={hit={},draw={},move=moveId,tick=n}
   s.t=n/60
   if moveId=='WT20' and w.cast and w.cast.key=='WT16' and w.cast.freeze<100 then
    w.cast.freeze=100
   end
   gate.finish(s,w,spec,1/60)
   if w.cast then
    castStarted=true
    frame.actualMove=w.cast.key
    frame.castTick=w.cast.t
   else
    frame.actualMove=nil
    frame.castTick=0
   end
   local f={weeklyBoss={},draws={}}
   gate.observe(f,s,w,spec,'rect','standard')
   for _,d in ipairs(f.draws) do
    if d.kind=='rect' and d.color=='#ff7a5244' then
     frame.draw[#frame.draw+1]={d.x,d.y,d.w,d.h}
    end
   end
   return frame
  end
 end
end
