return function(C,M)
 local controller={}
 local previousFactor,previousAvoid,damageActor=C.fieldMoveFactor,C.aiAvoidTarget,C.damageActor
 local cancelInput={jump=true,drop=true,dodge=true,normal=true,skill1=true,skill2=true,skill3=true,skill4=true}
 local queenMoves={WT06=true,WT07=true,WT08=true,WT12=true,WT13=true}
 local transient={WT09=true,WT16=true,WT17=true,WT18=true,WT19=true}
 local function active(s) return s.actors[s.active] end
 local function clamp(x,lo,hi) return math.max(lo,math.min(hi,x)) end
 local function fromU(s,u) return s.board.left+s.board.unit*u end
 local function board(s,x) return clamp(x,s.board.left+13,s.board.right-13) end
 local function weakKeys() return setmetatable({},{__mode='k'}) end
 local function log(s,w,key,actor,n)
  local room=s.coopWorld or (s.coop and s.coop.weeklySlot==w and s.coop)
  if room then
   for _,member in ipairs(room.members) do
    if member.online and C.sharesCoopField(member.state) then
     C.combatEvent(member.state,'gate:'..key,actor or 0,w.primary.id,n or 0)
    end
   end
  else C.combatEvent(s,'gate:'..key,actor or 0,w.primary.id,n or 0) end
 end
 local function controls(w,s)
  local input=w.controls[s]
  if not input then input={};w.controls[s]=input end
  return input
 end
 local function contribute(s,w,actor)
  if s.coop and s.coop.weeklySlot==w and C.sharesCoopField(s) then C.coopContact(s,w.primary,actor) end
 end
 local function present(s,party,a)
  if not party or not a or a.hp<=0 or active(party)~=a then return false end
  return not s.coopWorld or (party.coop==s.coopWorld and party.coopMember.online and C.sharesCoopField(party))
 end
 local function remove(s,e)
  for i=#s.enemies,1,-1 do if s.enemies[i]==e then table.remove(s.enemies,i) end end
 end
 local function clearAuras(e)
  e.aura=nil;e.burning=nil;e.applicationClocks=nil
 end
 local function royalMax(spec) return spec.kingHp+spec.queenHp end
 local function syncHP(w,spec)
  local hp=w.king.hp+w.queen.hp+(w.stage=='royal' and 0 or royalMax(spec))
  if hp>0 then w.primary.hp=hp end
 end
 local function available(w,e)
  if w.stage=='royal' then return e.hp>0 end
  return e==((w.stage=='queen') and w.queen or w.king) and e.hp>0
 end
 local function targetable(w,yes)
  for _,e in ipairs({w.king,w.queen}) do
   local live=yes and available(w,e)
   e.invulnerable=not live;e.underground=not live;e.noAutoTarget=not live
  end
 end
 local function cancelHold(w,c,reason,s)
  local h=c.hold
  if not h then return end
  log(s,w,'WT20:cancel:'..reason,h.actor.id)
  c.hold=nil
  if reason~='released' then controls(w,h.party).requireRelease=true end
 end
 local function transition(s,w,spec,stage)
  w.stage=stage;w.index=1;w.phase='available';w.rest=spec.restTicks;w.cast=nil
  w.king.x=fromU(spec,stage=='king' and 1.8 or 3.4);w.queen.x=fromU(spec,6.55)
  for _,e in ipairs({w.king,w.queen}) do clearAuras(e) end
  targetable(w,true);syncHP(w,spec);log(s,w,'phase:'..stage)
 end
 local function start(s,w,spec,key)
  if w.cast then cancelHold(w,w.cast,'target',s) end
  local first=queenMoves[key] and w.queen or w.king
  if first.hp<=0 then first=first==w.king and w.queen or w.king end
  local a=M.target(s,first.x) or first
  local c={key=key,move=spec.moves[key],t=0,body=first,x=first.x,dir=a.x>=first.x and 1 or -1,
   mark=board(spec,a.x),points={},shots={},seen={}}
  w.cast=c;w.phase='warning'
  targetable(w,not (key=='WT03' or key=='WT05' or key=='WT09' or key=='WT18'))
  if key=='WT03' then
   c.pawns={}
   for i,u in ipairs(spec.charge.pawnU) do c.pawns[i]={x=fromU(spec,u),home=fromU(spec,u),next=90+i*44} end
   c.shield=#c.pawns;c.failures=0;c.next=0
  elseif key=='WT05' then
   c.g=c.move.shield_units;c.last=weakKeys();c.casts=weakKeys()
   w.king.invulnerable=false;w.king.noAutoTarget=false;w.king.underground=false
  elseif key=='WT16' or key=='WT17' then
   c.freeze=0;c.ready=0;c.freezeBy=c.move.freeze_completed_by or c.move.deadline_ticks-1
   if key=='WT17' then
    w.king.x=fromU(spec,spec.charge.royalKingU);w.queen.x=fromU(spec,spec.charge.royalQueenU)
    c.body=w.queen;c.tsunamiDamage=weakKeys()
   else w.king.x=spec.center end
  elseif key=='WT19' then
   c.donor=w.king.hp>0 and w.king or w.queen;c.receiver=c.donor==w.king and w.queen or w.king
  end
  log(s,w,key)
  return c
 end
 local function contact(s,w,spec,e,cast,mult,color,element)
  if e.hp<=0 or e.invulnerable then return false end
  local c=w.cast
  local tick=w.contactTick or c and c.t
  if c and c.key=='WT05' then
   if tick>=c.move.total or c.g<=0 or e~=w.king then return false end
   local root=cast.rootCast or cast
   local clock=w.clock+tick-c.t
   local a=s.actors[cast.id]
   if not a or c.casts[root] or clock<(c.last[a] or -math.huge)+24 then return false end
   c.casts[root]=true;c.last[a]=clock
   local n=math.min(c.g,element=='physical' and 1 or 2)
   c.g=c.g-n;log(s,w,'WT05:barrier',cast.id,n)
   contribute(s,w,cast.id)
   return true
  end
  if c and c.key=='WT18' and tick>=c.move.exposure[2] then return false end
  local floor=w.stage=='king' and e==w.king and math.floor(spec.pieceKingHp*.25) or 0
  local resist=C.enemyResistance(cast,e,element)
  if resist>=1 then return false end
  local n,critical=C.enemyHitDamage(s,cast,e,mult,element,resist)
  n=math.min(e.hp-floor,n)
  if n<=0 then return false end
  e.hp=e.hp-n
  if e.hp<=0 then e.underground=true;e.noAutoTarget=true;clearAuras(e) end
  s.hits=s.hits+1;s.damage=s.damage+n
  C.combatNumber(s,e,critical and n..'!' or n,color)
  C.combatEvent(s,'hit',cast.id,e.id,n,cast.key)
  local event=s.events[#s.events]
  event.element=element;event.reaction=cast.reaction or false;event.critical=not not critical
  contribute(s,w,cast.id)
  syncHP(w,spec)
  local prevFrozen=e.frozen or 0
  if e.hp>0 and C.afterElementHit then C.afterElementHit(s,cast,e,cast.applicationElement or element,element,n) end
  if c and (c.key=='WT16' or c.key=='WT17') and e==c.body and c.freeze<100 and c.t<=c.freezeBy then
   local froze=(e.frozen or 0)>prevFrozen
   if froze then
    local a=s.actors[cast.id]
    c.freezeLast=c.freezeLast or weakKeys()
    if a and w.clock>=(c.freezeLast[a] or -math.huge)+24 then
     c.freezeLast[a]=w.clock
     c.freeze=math.min(100,c.freeze+25)
     log(s,w,'WT20:freeze',a.id,c.freeze)
    end
   end
  end
  return true
 end
 local function royal(s,w,spec)
  for _,data in ipairs({{w.king,spec.kingHp},{w.queen,spec.queenHp}}) do
   local e=data[1]
   e.hp=data[2];e.maxhp=e.hp;e.generation=e.generation+1;clearAuras(e)
  end
  w.stage='royal';w.index=1
  w.king.x,w.queen.x=fromU(spec,2.9),fromU(spec,6.8)
  w.primary.fieldMembers={w.king,w.queen}
  syncHP(w,spec);targetable(w,false);log(s,w,'WT09:pair')
 end
 function controller.spawn(s,w,spec)
  w.clock,w.remainder=0,0;w.reviveLeft=spec.moves.WT19.revive_budget_total
  w.pawnsDone=false;w.controls=weakKeys();w.contactTick=nil
  local function body(id,hp,x,dir)
   local e={id=spec.entity+id,hp=hp,maxhp=hp,x=x,y=spec.floorY,hitTop=spec.floorY-86,hitBottom=spec.floorY,
    hitHalfWidth=22,dir=dir,level=spec.level,custom=true,boss=true,noRewards=true,weeklyPart=true,warning=0,respawn=math.huge,generation=1}
   e.onCastContact=function(state,cast,_,mult,color,element) return contact(state,w,spec,e,cast,mult,color,element) end
   return e
  end
  w.king=body(1,spec.pieceKingHp,fromU(spec,2),1);w.queen=body(2,spec.pieceQueenHp,fromU(spec,6.55),-1)
  transition(s,w,spec,'king');w.rest=spec.noticeTicks
 end
 function controller.attach(s,w,spec)
  s.enemies[#s.enemies+1]=w.king;s.enemies[#s.enemies+1]=w.queen
  for _,party in ipairs(s.parties or {s}) do
   party.grappleNodes={};party.selectedGrapple=nil
   for _,a in ipairs(party.actors) do a.grapple=nil end
  end
 end
 function controller.cleanup(s,w)
  if w.cast then cancelHold(w,w.cast,'scene',s) end
  w.cast=nil;w.contactTick=nil;w.controls=weakKeys()
  remove(s,w.king);remove(s,w.queen)
 end
 local function rest(w,spec)
  w.cast=nil;w.phase='available';w.rest=spec.restTicks;targetable(w,true)
 end
 local function choose(s,w,spec)
  if w.stage=='king' and not w.pawnsDone then start(s,w,spec,'WT03');return end
  if w.stage=='king' and w.king.hp<=math.floor(spec.pieceKingHp*.25) then transition(s,w,spec,'queen');return end
  local royalPhase=w.stage=='royal'
  local list=royalPhase and spec.royalOrder or w.stage=='queen' and spec.queenOrder or spec.kingOrder
  local key=list[w.index];w.index=w.index%#list+1
  if royalPhase and (w.king.hp<=0 or w.queen.hp<=0) then
   if key=='WT17' or key=='WT14' or key=='WT15' or (w.king.hp<=0 and not queenMoves[key]) or
      (w.queen.hp<=0 and queenMoves[key]) then key=w.king.hp<=0 and 'WT12' or 'WT10' end
  end
  start(s,w,spec,key)
 end
 local function resolveDeaths(s,w,spec)
  if w.stage=='royal' then
   if w.king.hp<=0 and w.queen.hp<=0 then
    local party=s.parties and s.parties[1] or s
    C.defeatEnemy(party,w.primary,party.active);return true
   end
   local dead=w.king.hp<=0 and w.king or w.queen.hp<=0 and w.queen
   if dead and not dead.retired and (not w.cast or w.cast.key~='WT19') then start(s,w,spec,'WT19');return true end
  elseif w.stage=='queen' and w.queen.hp<=0 then transition(s,w,spec,'finish');return true
  elseif w.stage=='finish' and w.king.hp<=0 and (not w.cast or w.cast.key~='WT09') then
   start(s,w,spec,'WT09');return true
  end
  return false
 end
 local function newRun(s,t)
  local a,party=M.target(s)
  if a and a.hp>0 then return {start=t,seen={},actor=a,party=party} end
 end
 -- WT03 always starts from the left edge and only runs right. WT17 restarts from wherever the
 -- previous charge stopped (GAME_BEFORE_THE_GATE.md: 空振りなら到達点から次の誘導), so it heads
 -- toward the target on either side.
 local function chargeGoal(w,spec,a,both)
  local from=w.king.x
  local max=spec.charge.rangeU*spec.board.unit
  local goal=board(spec,from+clamp(a.x-from,-max,max))
  return both and goal or math.max(from,goal)
 end
 local queenFront=.74
 -- The king's front edge meets the frozen queen: the only WT17 success test (no lure-position rule).
 local function reachesQueen(w,spec,goal)
  return goal>=w.king.x and goal+spec.board.unit*queenFront>=w.queen.x
 end
 local pawnFront=.29
 local function pawnReach(spec)
  local cfg=spec.charge
  local from=fromU(spec,cfg.kingStartU)
  return from,math.min(from+cfg.rangeU*spec.board.unit,board(spec,spec.board.right))+spec.board.unit*pawnFront
 end
 local function chargeLock(w,spec,run,both)
  local from=w.king.x
  run.origin=from
  run.goal=chargeGoal(w,spec,run.actor,both)
  run.prior=from;w.king.dir=run.goal>=from and 1 or -1
 end
 local function chargeMove(s,w,spec,c,run,i,length)
  local x=run.origin+(run.goal-run.origin)*(i+1)/length
  local lo,hi=math.min(run.prior,x),math.max(run.prior,x)
  local impact
  if c.key=='WT03' then
   local front=spec.board.unit*pawnFront
   for _,pawn in ipairs(c.pawns) do
    if not pawn.broken and pawn.x>=lo and pawn.x<=hi+front then impact=pawn;break end
   end
  else
   local front=spec.board.unit*queenFront
   if w.queen.x>=lo and w.queen.x<=hi+front then impact=w.queen end
  end
  local separation=c.key=='WT03' and 12 or spec.board.unit*queenFront
  w.king.x=impact and math.min(x,impact.x-separation) or x
  if impact then return impact end
  M.damage(s,w,spec,c,{M.band(lo-13,hi+13,spec.floorY,.9*spec.board.unit,M.gold)},
   run.seen,spec.damage.charge,w.king)
  run.prior=x
 end
 local function pawnTick(s,w,spec,c)
  local cfg=spec.charge
  if not c.run and c.t>=c.next then
   -- GAME_BEFORE_THE_GATE.md WT03: with no pawn left on any reachable line, do not charge.
   -- Keep the broken count and move only the surviving pawns back to their home squares.
   local lo,hi=pawnReach(spec)
   local route=false
   for _,pawn in ipairs(c.pawns) do
    if not pawn.broken and pawn.x>=lo and pawn.x<=hi then route=true;break end
   end
   if not route then
    for _,pawn in ipairs(c.pawns) do
     if not pawn.broken then
      pawn.x=clamp(pawn.home,lo+spec.board.unit,hi)
      pawn.attack=nil;pawn.next=math.max(pawn.next,c.t+cfg.pawnWarn)
     end
    end
    log(s,w,'WT03:replace',0,c.shield);c.next=c.t+50
    return
   end
   c.run=newRun(s,c.t);w.king.x=fromU(spec,cfg.kingStartU)
   if c.run then log(s,w,'WT04',c.run.actor.id,c.shield) end
  end
  local run=c.run
  if run then
   local t=c.t-run.start
   if t<cfg.lock and not present(s,run.party,run.actor) then
    c.run=newRun(s,c.t)
    if c.run then log(s,w,'WT04',c.run.actor.id,c.shield) end
   elseif t==cfg.lock then chargeLock(w,spec,run);log(s,w,'WT04:lock',run.actor.id,run.goal)
   elseif t>=cfg.active[1] and t<cfg.active[2] and not run.hit then
    local pawn=chargeMove(s,w,spec,c,run,t-cfg.active[1],cfg.active[2]-cfg.active[1])
    if pawn then
     pawn.broken=true;run.hit=true;c.shield=c.shield-1;c.failures=0
     contribute(run.party,w,run.actor.id)
     log(s,w,'WT04:pawn',run.actor.id,c.shield)
     if c.shield==0 then w.pawnsDone=true;start(s,w,spec,'WT18');return end
    end
   elseif t==cfg.finish then
    if not run.hit then c.failures=c.failures+1;log(s,w,'WT04:miss',run.actor.id,c.failures) end
    c.run=nil;c.next=c.t+(c.failures>=3 and 84 or 50)
   end
  end
  for _,p in ipairs(c.pawns) do
   if not p.broken then
    if p.attack then
     local a=p.attack
     if c.t>=a.at and c.t<a.at+8 then
      M.damage(s,w,spec,c,{M.band(p.x,p.x+a.dir*.8*spec.board.unit,spec.floorY,64,M.fire)},a.seen,spec.damage.pawn)
     elseif c.t>=a.at+8 then p.attack=nil;p.next=c.t+cfg.pawnGap end
    elseif c.t>=p.next then
     local a=M.target(s,p.x)
     if a and math.abs(a.x-p.x)<=.8*spec.board.unit then
      p.attack={at=c.t+cfg.pawnWarn,dir=a.x>=p.x and 1 or -1,seen={}}
     end
    end
   end
  end
 end
 local function frostAt(spec,a)
  if not a.ground or math.abs(a.y-spec.floorY)>5 then return end
  local move=spec.moves.WT20
  for i,u in ipairs(move.context_positions_U) do
   if math.abs(a.x-fromU(spec,u))<=move.context_radius_U*spec.board.unit then return i end
  end
 end
 local function summonRun(s,w,spec,c)
  if c.t>c.move.last_retry_start_tick then return end
  -- The king was placed at 2U when WT17 began; retries start where the last charge stopped.
  c.run=newRun(s,c.t)
  if c.run then log(s,w,'WT17:lead',c.run.actor.id,c.t) end
 end
 local function freezeTick(s,w,spec,c)
  local mode=spec.moves.WT20
  if c.freeze<100 and c.t<=c.freezeBy then
   local h=c.hold
   if h then
    local a,control=h.actor,controls(w,h.party)
    if not control.held or not present(s,h.party,a) or h.at~=frostAt(spec,a) or a.channel then
     cancelHold(w,c,not control.held and 'released' or 'owner',s);h=nil
    end
   end
   if h and c.t-h.start>=mode.context_channel_ticks then
    c.hold=nil;c.ready=c.t+mode.context_cooldown_ticks;controls(w,h.party).requireRelease=true
    c.freeze=math.min(100,c.freeze+mode.context_gain)
    log(s,w,'WT20:complete',h.actor.id,c.freeze);contribute(h.party,w,h.actor.id)
    if c.freeze==100 then
     if c.key=='WT16' then start(s,w,spec,'WT18');return end
     summonRun(s,w,spec,c)
    end
   elseif not h and c.t>=c.ready then
    for _,party in ipairs(s.parties or {s}) do
     local a,control=active(party),controls(w,party)
     local at=frostAt(spec,a)
     if control.held and not control.requireRelease and a.hp>0 and a.lock<=0 and not a.channel and at then
      c.hold={party=party,actor=a,at=at,start=c.t}
      log(s,w,'WT20:hold',a.id,at)
      break
     end
    end
   end
  else cancelHold(w,c,'deadline',s) end
  local run=c.run
  if run and c.t<c.move.deadline_ticks then
   local t=c.t-run.start
   local window=c.move.charge_window_offset
   -- Preparation is [s,s+210): a target lost at s+210 or later keeps the locked line.
   if t<c.move.lock_offset and not present(s,run.party,run.actor) then
    c.run=nil;summonRun(s,w,spec,c)
   elseif t==c.move.lock_offset then
    chargeLock(w,spec,run,true);log(s,w,'WT17:lock',run.actor.id,run.goal)
   elseif t>=window[1] and t<window[2] then
    if chargeMove(s,w,spec,c,run,t-window[1],window[2]-window[1]) then
     contribute(run.party,w,run.actor.id)
     log(s,w,'WT17:collision',run.actor.id,w.king.x)
     start(s,w,spec,'WT18').lureCollision=true
     return
    end
   elseif t==window[2] then
    c.run=nil;c.lureMissed=true
    log(s,w,'WT17:miss',run.actor.id,c.t);summonRun(s,w,spec,c)
   end
  end
  local window=c.move.failure_window
  if c.t>=window[1] and c.t<window[2] then
   cancelHold(w,c,'deadline',s)
   M.damage(s,w,spec,c,{M.band(spec.board.left,spec.board.right,spec.floorY,350,M.water)},c.seen,
    spec.damage.catastrophe,nil,c.tsunamiDamage)
   w.phase='active'
  end
 end
 local function bishopTick(s,w,spec,c)
  if c.g==0 then start(s,w,spec,'WT18');return end
  local cycle=c.t%c.move.pulse_period_ticks
  if cycle==0 then c.seen={};c.points={} end
  if cycle==c.move.relative_lock_tick then
   local a=M.target(s,w.king.x)
   local x=a and a.x or c.mark
   for i=-1,1 do c.points[i+2]=board(spec,x+i*105) end
  end
  for i,win in ipairs(c.move.windows) do
   if cycle>=win[1] and cycle<win[2] then
    local x=c.points[i] or c.mark
    c.seen[i]=c.seen[i] or {}
    M.damage(s,w,spec,c,{M.band(x-38,x+38,spec.floorY,120,M.violet)},c.seen[i],spec.damage.normal)
   end
  end
 end
 local function revive(s,w,spec,c)
  local donor,receiver,move=c.donor,c.receiver,c.move
  if donor.hp>donor.maxhp*move.donor_threshold_fraction and w.reviveLeft>0 then
   local n=math.min(math.floor(donor.hp*move.donor_fraction),receiver.maxhp)
   donor.hp=donor.hp-n;receiver.hp=n;receiver.generation=receiver.generation+1;clearAuras(receiver)
   w.reviveLeft=w.reviveLeft-1
   w.transferResult={amount=n,to=receiver==w.king and 'king' or 'queen',untilTick=w.clock+120}
   log(s,w,'WT19:transfer',0,n)
  else receiver.retired=true;log(s,w,'WT19:retire') end
  syncHP(w,spec);rest(w,spec)
 end
 local function tick(s,w,spec)
  w.clock=w.clock+1
  if resolveDeaths(s,w,spec) then return end
  if not w.cast then
   if w.rest>0 then w.rest=w.rest-1 else choose(s,w,spec) end
   return
  end
  local c=w.cast
  c.t=c.t+1
  c.activeZones={}
  w.phase=c.move.recovery and c.t>=c.move.recovery and 'recover' or 'warning'
  if c.key=='WT03' then pawnTick(s,w,spec,c);return end
  if c.key=='WT19' then
   if c.t>=c.move.revive_channel_ticks then revive(s,w,spec,c) end
   return
  end
  if c.t>=c.move.total then
   if c.key=='WT05' then
    if c.g==0 then start(s,w,spec,'WT18');return end
    for _,a in ipairs(s.actors) do
     local party=s.actorOwners and s.actorOwners[a] or s
     if a.hp>1 then C.damageActor(party,a,math.min(a.hp-1,spec.damage.fallback),w.king,false,true,'fallback') end
    end
    log(s,w,'WT05:expired')
   end
   rest(w,spec);return
  end
  if c.key=='WT05' then bishopTick(s,w,spec,c)
  elseif c.key=='WT09' then
   if c.t==192 then royal(s,w,spec) end
  elseif c.key=='WT16' or c.key=='WT17' then freezeTick(s,w,spec,c)
  elseif c.key=='WT18' then
   local exposure=c.move.exposure
   local open=c.t>=exposure[1] and c.t<exposure[2]
   targetable(w,open);w.phase=open and 'exposure' or 'collapse'
  else M.step(s,w,spec,c) end
 end
 function controller.beforeAction(s,w,key)
  local c=w.cast
  if c and c.hold and c.hold.party==s and cancelInput[key] then cancelHold(w,c,'action',s) end
 end
 function controller.leaveCoop(s,w)
  local c=w.cast
  if c and c.hold and c.hold.party==s then cancelHold(w,c,'scene',s) end
  w.controls[s]=nil
 end
 local function readInput(s,w,input)
  local control=controls(w,s)
  if not input.interact then control.requireRelease=false end
  control.held=input.interact and not (input.jump or input.attack or s.auto)
  local c=w.cast
  if c and c.hold and c.hold.party==s and input.interact and not control.held then cancelHold(w,c,'action',s) end
 end
 function controller.prepare(s,w,spec,input,dt)
  if s.coopWorld then
   for _,member in ipairs(s.coopWorld.members) do
    if member.online and C.sharesCoopField(member.state) then readInput(member.state,w,member.input or {}) end
   end
  else readInput(s,w,input) end
  local c=w.cast
  if not c then return end
  w.contactTick=c.t+math.floor(w.remainder+math.min(dt,1/30)*60+1e-8)
 end
 function controller.finish(s,w,spec,dt)
  w.contactTick=nil
  w.remainder=w.remainder+math.min(dt,1/30)*60
  while w.remainder>=1-1e-8 and w.primary.hp>0 do w.remainder=w.remainder-1;tick(s,w,spec) end
  if not s.parties or w.primary.hp<=0 then return end
  for _,a in ipairs(s.actors) do if a.hp>0 then return end end
  if w.cast then cancelHold(w,w.cast,'scene',s) end
  w.cast=nil;w.rechallenge=true;targetable(w,false)
 end
 local function live(s)
  local w,spec=C.currentWeeklyBoss(s)
  if w and spec.controller=='game_before_gate' and not w.waitUntil then return w,spec end
 end
 function C.damageActor(s,a,amount,source,blockable,telegraphed,skill)
  local dealt=damageActor(s,a,amount,source,blockable,telegraphed,skill)
  if dealt>0 then
   local w=live(s)
   local h=w and w.cast and w.cast.hold
   if h and h.actor==a then cancelHold(w,w.cast,'damage',s) end
  end
  return dealt
 end
 function C.fieldMoveFactor(s,a)
  local w,spec=live(s)
  local c=w and w.cast
  local base=previousFactor and previousFactor(s,a) or 1
  if c and c.key=='WT14' and c.whirl then
   local z=c.move.control_regions[1]
   if c.t>=z.active[1] and c.t<z.active[2] and math.abs(a.x-c.whirl)<=.6*spec.board.unit and a.y>=spec.floorY-45 then
    return base*z.speed_floor_ratio
   end
  end
  return base
 end
 function C.aiAvoidTarget(s,a)
  local w,spec=live(s)
  local c=w and w.cast
  if c and c.run and c.run.goal and not c.run.hit then
   local lo,hi=math.min(c.run.origin,c.run.goal),math.max(c.run.origin,c.run.goal)
   if a.x>=lo-30 and a.x<=hi+30 then return hi+51<940 and hi+51 or lo-51 end
  elseif c and not transient[c.key] and c.key~='WT03' and c.key~='WT05' then
   for _,z in ipairs(M.warnings(w,spec,c)) do
    if z.at-c.t<=35 and M.inside(a,z) then
     local left,right=z.lo-23,z.hi+23
     if left>=24 and (right>936 or a.x-left<right-a.x) then return left end
     if right<=936 then return right end
    end
   end
  end
  if previousAvoid then return previousAvoid(s,a) end
 end
 local framedLandings={WT01=true,WT08=true,WT13=true,WT15=true}
 local function painter(f,s)
  return function(x,y,width,height,color,opacity)
   if width<=0 or height<=0 then return end
   f.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=width,h=height,color=color,opacity=opacity}
  end
 end
 local function stepBoots(rect,c,e,x,y)
  if not c or c.key~='WT01' or c.body~=e then return end
  for i,win in ipairs(c.move.windows) do
   local age=c.t-win[1]
   if c.points[i] and age>=-25 and age<23 then
    local origin=i==1 and c.x or c.points[i-1]
    local dir=c.points[i]<origin and -1 or c.points[i]>origin and 1 or c.dir
    local swing=age<0 and math.sin(math.pi*(age+25)/25) or 0
    local press=age>=0 and (1-age/23) or 0
    local leading=54+math.floor(swing*(i==3 and 14 or 10)+press*8)
    local rise=math.floor(swing*(i==3 and 22 or 16)+.5)
    local function boot(side,reach,lift)
     local function plate(offset,top,width,height,color)
      local left=side>0 and offset or -offset-width
      rect(x+left,y+top,width,height,color)
     end
     -- The hinge stays attached to the plinth; both soles end at or above its baseline.
     plate(36,-13,10,9,'#753347')
     plate(42,-13-lift,7,9+lift,'#753347')
     plate(44,-14-lift,reach-44,7,'#934357')
     plate(reach-7,-12-lift,9,10,'#753347')
     plate(reach-8,-7-lift,17,7,'#693045')
     plate(reach-6,-5-lift,13,3,'#d6a46c')
    end
    boot(-dir,49+math.floor(press*4),0)
    boot(dir,leading,rise)
    return
   end
  end
 end
 local function chessEscort(rect,c,w,spec)
  if not c then return end
  local gold=M.gold;local dark='#693045';local light='#d6a46c'
  if c.key=='WT02' then
   for _,p in ipairs(c.shots) do
    local x,y,d=p.x,p.y,p.dx<0 and -1 or 1
    rect(x-10,y-11,20,5,dark)
    for i=-1,1 do rect(x+i*7-2,y-15,4,5,gold) end
    rect(x-7,y-6,14,13,dark);rect(x-12,y+6,24,4,light)
    rect(x+d*12-3,y-3,6,3,gold)
   end
   for i,win in ipairs(c.move.windows) do
    local age=c.t-win[1]
    if age>=-30 and age<win[2]-win[1] then
     local z=M.shapes(w,spec,c,i)[1]
     local u=math.min(1,(age+30)/30)
     local goal=(z.lo+z.hi)/2
     local d=goal<c.x and -1 or 1
     local x=goal-d*37*(1-u)
     local y=z.y-7-29*math.sin(math.pi*u)
     rect(x-10,y-9,18,7,dark);rect(x+d*6-3,y-15,6,10,light)
     rect(x+d*10-5,y-18,11,5,gold);rect(x+d*13-3,y-15,6,4,light)
     rect(x+d*7-2,y-21,4,4,dark)
     rect(x-9,y-3,5,4,dark);rect(x+4,y-3,5,4,dark)
    end
   end
  elseif c.key=='WT03' and c.run then
   local run=c.run
   local age=c.t-run.start
   if run.goal and age>=spec.charge.lock and age<spec.charge.active[2] and not run.hit then
    local d=w.king.dir
    local x=w.king.x+d*39;local y=w.king.y
    rect(x-15,y-27,30,6,dark)
    rect(x+d*12-4,y-32,8,7,light)
    if run.goal~=run.origin then rect(x+d*16-3,y-31,6,3,gold) end
    for _,n in ipairs({-9,9})do
     rect(x+n-4,y-21,8,8,dark);rect(x+n-2,y-19,4,4,light)
    end
   end
  end
 end
 local function piece(rect,x,y,kind,land,compression)
  local pawn=kind=='pawn'
  local h=(pawn and 41 or kind=='king' and 127 or 141)-(compression or 0)
  local r=pawn and 19 or kind=='king' and 44 or 31
  local dark='#542438';local red='#a23b50';local gold=M.gold
  rect(x-r,y-9,r*2,9,dark);rect(x-r+3,y-12,r*2-6,4,gold)
  rect(x-r*.66,y-h+22,r*1.32,h-31,dark);rect(x-r*.3,y-h+25,r*.57,h-37,red)
  rect(x-r*.75,y-h+18,r*1.5,7,gold)
  rect(x-r*.60,y-h+5,r*1.2,15,red)
  if pawn then rect(x-8,y-h,16,6,red);rect(x-4,y-h+6,8,4,gold)
  elseif kind=='king' then
   rect(x-7,y-h-7,14,24,gold);rect(x-18,y-h+1,36,8,gold)
  else
   for i=-1,1 do rect(x+i*13-4,y-h-6,8,18,gold) end
   rect(x-5,y-h+20,10,8,M.ice)
  end
  if land then rect(x-r-5,y-3,2*r+10,3,'#fff0cd') end
 end
 local ease=C.stygianEase
 local function pieceStep(c,e)
  if not c or c.key~='WT01' or c.body~=e then return e.x,e.y,0 end
  for i,window in ipairs(c.move.windows) do
   local at=c.t-window[1]
   local destination=c.points[i]
   if destination and at>=-25 and at<0 then
    local u=(at+25)/25
    return e.x+(destination-e.x)*ease(u),e.y-4*u*(1-u)*(i==3 and 32 or 22),0
   elseif at>=0 and at<23 then
    return e.x,e.y,(i==3 and 20 or 13)*(1-ease(at/23))
   end
  end
  return e.x,e.y,0
 end
 -- Royal key poses from the order-57 (king) and order-58 (queen) game-shape redraw sheets: a round king
 -- with a white belly and a slim queen in a long flared dress
 -- (evidence/gate-king-weekly-pose-audit.json, evidence/gate-queen-weekly-pose-audit.json). The first
 -- cell of each sheet is the idle. Each sprite's legacy height is its height at the idle's display scale
 -- (crown tip to sole: king 136 px, queen 180 px, against the 88 px traveler) and its pivot is the sole
 -- line (the queen's hem), so drawing at that height keeps one scale and floor. The king's cells face
 -- right and the queen's face left, like their idles. GAME_BEFORE_THE_GATE.md WT09..WT19.
 local function side(from,to,fallback)
  return to>from and 1 or to<from and -1 or fallback
 end
 local function kingStep(w,c,t)
  local key=c.key
  if key=='WT10' then
   -- Sword to the shoulder while the direction locks, slam [84,90), tackle [144,150), spin [210,222).
   return t<84 and 'shoulder' or t<144 and 'slam' or t<210 and 'tackle' or 'spin'
  elseif key=='WT11' then
   -- Shoulder the sword to the landing lock, leap t72..120, the blade meets the floor [120,132), draw the
   -- sword back up from the lane warning (t150), then point it down the lane as the rooks fly (t210, 246).
   return t<72 and 'shoulder' or t<120 and 'leap' or t<150 and 'slam' or t<210 and 'raise' or 'spin'
  elseif key=='WT14' then
   -- Wait while the queen sets the whirl, shoulder from the band lock (t180), the flame sweep [228,288).
   return t<180 and 'ready' or t<228 and 'shoulder' or 'spin'
  elseif key=='WT15' then
   -- Crouched in the cannon, flight from the launch burst [150,162), landing [228,240) braced on the
   -- sword, rising with it raised from RECOVERY.
   return t<150 and 'kneel' or t<228 and 'leap' or t<c.move.recovery and 'kneel' or 'raise'
  elseif key=='WT16' then
   -- The sword stands raised over the F ring; the deadline blast [720,726) brings it down.
   return t<c.move.failure_window[1] and 'raise' or 'slam'
  elseif key=='WT17' then
   -- Shoulder the sword once the charge line locks (s+210), charge through s+[258,294).
   local run=c.run
   if run and run.goal and not run.hit then
    local age=t-run.start
    return age<c.move.charge_window_offset[1] and 'shoulder' or 'tackle'
   end
   return 'ready'
  end
  return 'ready'
 end
 local function queenStep(w,c,t)
  local key=c.key
  if key=='WT12' then
   -- Four points on the raised staff, the spears thrown [90,102), the staff aimed at the water horse
   -- from its warning (t114) through [186,198).
   return t<90 and 'raise' or t<114 and 'throw' or 'thrust'
  elseif key=='WT13' then
   -- Raise the staff, set it on the floor for the inner ring [108,120), open both arms for the two outer
   -- bands [198,210).
   return t<108 and 'raise' or t<198 and 'ground' or 'spread'
  elseif key=='WT14' then
   -- Raise the staff to the whirl lock (t48), keep it on the floor while the whirl runs [96,300).
   return t<48 and 'raise' or t<c.move.control_regions[1].active[2] and 'ground' or 'ready'
  elseif key=='WT15' then
   -- Turn the staff to the cannon, aim it through the launch [150,162), open the arms while the king
   -- flies, lower the staff to the floor from RECOVERY.
   return t<60 and 'raise' or t<162 and 'thrust' or t<c.move.recovery and 'spread' or 'ground'
  elseif key=='WT16' then
   -- Low guard with the staff while the king holds the F ring.
   return 'low'
  elseif key=='WT17' then
   -- Arms open over the tsunami from t0; the freeze holds the pose until the wave or WT18.
   return 'spread'
  end
  return 'ready'
 end
 local holdAfter={WT10=true,WT11=true,WT12=true,WT13=true,WT14=true}
 -- Returns the pose key, the facing (1 right, -1 left) and the opacity of one royal body.
 local function royalPose(w,c,e,kind,eSplit,k,q)
  local king=kind=='king'
  local fallen,rise=king and 'kneel' or 'collapse','recover'
  local facing=e.dir or (king and 1 or -1)
  local dead=e.hp<=0 and not eSplit
  if dead then
   -- A fallen royal keeps its outline: low and faded (WT19).
   local sink=c and c.key=='WT19' and c.receiver==e and ease(c.t/(king and 29 or 43)) or 1
   return fallen,facing,1-.64*sink
  end
  if c and c.key=='WT09' then
   -- The king's feet land at t96 and he raises the sword; the queen lowers her staff at t144.
   if king then return c.t<144 and 'raise' or 'ready',facing,1 end
   return c.t<192 and 'ground' or 'ready',facing,1
  end
  if c and c.key=='WT18' then
   -- Both kneel through EXPOSURE [48,408) and rise in the recovery stance t408..480.
   return c.t<c.move.exposure[2] and fallen or rise,facing,1
  end
  if c and c.key=='WT19' and c.donor==e then
   -- The survivor points the sword or staff at the fallen partner.
   local other=king and q or k
   return king and 'spin' or 'thrust',side(e.x,other.x,facing),1
  end
  if w.transferResult and w.transferResult.to==kind and w.clock<w.transferResult.untilTick-120+38 then
   return rise,facing,1
  end
  if not c then return 'ready',facing,1 end
  local step=king and kingStep or queenStep
  local t=c.t
  if holdAfter[c.key] and c.move.recovery and t>=c.move.recovery then
   -- Hold the last strike pose for 30 ticks of RECOVERY, then stand ready.
   if t-c.move.recovery>=30 then return 'ready',facing,1 end
   t=c.move.recovery-1
  end
  local pose=step(w,c,t)
  if king and c.body==e then
   if c.key=='WT11' and c.shotDir and t>=c.move.locks[2] then facing=c.shotDir
   elseif c.key=='WT14' and c.dir then facing=c.dir end
  elseif not king then
   if c.key=='WT12' and t>=114 and c.mark then facing=side(e.x,c.mark,facing)
   elseif c.key=='WT14' then facing=side(e.x,c.whirl or c.mark or e.x,facing)
   elseif c.key=='WT15' and t<162 then facing=side(e.x,k.x,facing) end
  end
  return pose,facing,1
 end
 controller.royalPose=royalPose
 local titles={king='駒王',queen='女王駒',finish='駒王・終手',royal='王族二体'}
 function controller.observe(f,s,w,spec,mode,profile)
  local b,c,k,q=f.weeklyBoss,w.cast,w.king,w.queen
  b.formName=titles[w.stage]
  b.label=c and c.move.title or '構え直し'
  b.phaseHp=w.stage=='royal' and {{name='キング',hp=k.hp,max=k.maxhp},{name='クイーン',hp=q.hp,max=q.maxhp}} or
   {{name='駒王',hp=k.hp,max=spec.pieceKingHp},{name='女王駒',hp=q.hp,max=spec.pieceQueenHp},{name='王族二体',hp=royalMax(spec),max=royalMax(spec)}}
  local v={stage=w.stage,card=c and c.key,tick=c and c.t,bodies={},warnings={},revives=w.reviveLeft}
  if w.transferResult and w.clock<w.transferResult.untilTick then v.transferResult=w.transferResult end
  b.gate=v
  if w.primary.hp<=0 then return end
  local back={draws={},rectIndex=f.rectIndex,rectBatches=f.rectBatches};local backRect=painter(back,s)
  local eSplit=c and c.key=='WT09' and c.t>=96
  for _,e in ipairs({k,q}) do
   local kind=e==k and 'king' or 'queen'
   local visible=w.stage=='royal' or eSplit and (e==k or c.t>=144) or
    w.stage=='queen' and e==q or (w.stage=='king' or w.stage=='finish') and e==k
   if visible then
    local x=eSplit and fromU(spec,e==k and 2.9 or 6.8) or e.x
    local drawnRoyal=w.stage=='royal' or eSplit
    if drawnRoyal then
     local pose,facing,opacity=royalPose(w,c,e,kind,eSplit,k,q)
     local art=C.gateWeeklyArt[kind..'-'..pose]
     -- The king's cells face right and the queen's face left; the sheet pose carries the stance, so no
     -- warp or sink is added on top. The legacy height is the pose's height at the idle's scale.
     local flip=e==k and facing<0 or e==q and facing>0
     C.drawFieldDisplayArt(back,art,x-s.camera,e.y,art.profiles.legacy.height,mode,profile,flip,nil,nil,opacity)
    else
     local px,py,compression=pieceStep(c,e)
     stepBoots(backRect,c,e,px,py)
     piece(backRect,px,py,kind,w.phase=='active',compression)
    end
    v.bodies[#v.bodies+1]={kind=kind,x=x,hp=e.hp,max=e.maxhp,damageable=e.hp>0 and not e.invulnerable and not eSplit}
   end
  end
  chessEscort(backRect,c,w,spec)
  table.move(f.draws,1,#f.draws,#back.draws+1,back.draws);f.draws=back.draws
  if not c then return end
  local rect=painter(f,s);local a=active(s);local y=spec.floorY
  if c.key=='WT03' then
   v.pawns={};v.shield=c.shield;v.failures=c.failures
   for _,pawn in ipairs(c.pawns) do
    if not pawn.broken then
     piece(rect,pawn.x,y,'pawn',false);v.pawns[#v.pawns+1]={x=pawn.x}
     if pawn.attack then
      local x=pawn.x+pawn.attack.dir*.8*spec.board.unit
      rect(math.min(pawn.x,x),y-10,math.abs(x-pawn.x),3,M.fire)
     end
    end
   end
   if c.failures>=3 and v.pawns[1] then rect(v.pawns[1].x+34,y-7,46,5,M.ice) end
  elseif c.key=='WT05' then
   v.shield=c.g;v.maxShield=c.move.shield_units
   local cycle=c.t%c.move.pulse_period_ticks
   for i,win in ipairs(c.move.windows) do
    local x=c.points[i]
    if x and cycle<win[2] then
     for j=1,10 do rect(x-34+j*6,y-j*12,6,10,M.violet,cycle>=win[1] and 1 or .58) end
    end
   end
  elseif c.key=='WT16' or c.key=='WT17' then
   local mode=spec.moves.WT20
   local h=c.hold
   v.freeze=c.freeze;v.freezeBy=c.freezeBy;v.deadline=c.move.deadline_ticks
   v.nearFrost=frostAt(spec,a);v.frostReady=math.max(0,c.ready-c.t);v.hold=h and h.party==s and c.t-h.start or nil
   v.frostOwner=h and h.party.coopMember and h.party.coopMember.id
   v.releaseRequired=controls(w,s).requireRelease or false
   v.canFrost=c.freeze<100 and c.t<=c.freezeBy
   if v.canFrost then
    for _,u in ipairs(mode.context_positions_U) do
     local x=fromU(spec,u)
     rect(x-16,y-23,32,23,'#375575');rect(x-11,y-30,22,11,M.ice)
     rect(x-14,y-37,28,3,c.t>=c.ready and '#fff6e7' or '#64849d')
    end
   end
   if c.freeze>0 then
    for i=1,c.freeze/25 do rect(c.body.x-22+i*9,y-176,6,8,M.ice) end
    if c.freeze==100 then
     rect(c.body.x-31,y-2,62,5,M.ice);rect(c.body.x-31,y-113,4,111,M.ice,.65);rect(c.body.x+27,y-113,4,111,M.ice,.65)
    end
   end
   if c.key=='WT17' and c.run then
    v.lure=fromU(spec,c.move.lure_min_x_U)
    rect(v.lure,y-8,155,3,M.ice,.88)
    rect(v.lure,y-62,2,54,M.ice,.74)
   end
   if c.key=='WT17' then
    v.lureMissed=c.lureMissed
    v.tsunami=c.t>=c.move.failure_window[1]
    v.tsunamiDamage=c.tsunamiDamage[a]
   end
   if c.t>=c.move.deadline_ticks-50 and c.t<c.move.failure_window[2] and not c.run then
    rect(spec.board.left,y-13,spec.board.right-spec.board.left,7,M.water,c.t>=c.move.deadline_ticks and 1 or .7)
   end
  elseif c.key=='WT18' then
   v.lureCollision=c.lureCollision
   v.exposureEnded=c.t>=c.move.exposure[2]
   if w.phase=='exposure' then v.exposure=c.move.exposure[2]-c.t end
  elseif c.key=='WT19' then
   v.transfer=c.move.revive_channel_ticks-c.t
   rect(math.min(k.x,q.x),y-55,math.abs(k.x-q.x),3,M.gold,.75)
  end
  if c.run then
   local run=c.run
   v.run={t=c.t-run.start,goal=run.goal,owner=run.actor.id,hit=run.hit,
    member=run.party.coopMember and run.party.coopMember.id,mine=run.party==s}
   if v.lure then
    if run.goal then
     v.run.chargeIn=math.max(0,c.move.charge_window_offset[1]-v.run.t)
    else
     v.run.lockIn=math.max(0,c.move.lock_offset-v.run.t)
     v.run.ready=reachesQueen(w,spec,chargeGoal(w,spec,run.actor,true))
    end
   end
   local marked=run.goal or run.actor.x
   local victim=run.actor
   if victim.hp>0 and (run.party==s or run.party.coop==s.coop and v.run.member and
       run.party.coopMember.online and C.sharesCoopField(run.party)) then
    rect(victim.x-10,victim.y-105,20,6,M.gold);rect(victim.x-7,victim.y-111,4,7,M.gold);rect(victim.x+3,victim.y-111,4,7,M.gold)
   end
   local from=run.origin or k.x
   if not run.hit then rect(math.min(from,marked),y-6,math.abs(from-marked),4,M.gold,run.goal and 1 or .58) end
  end
  if not transient[c.key] and c.key~='WT03' and c.key~='WT05' then
   v.warnings=M.warnings(w,spec,c)
   for index=1,#v.warnings do
    local z=v.warnings[framedLandings[c.key] and #v.warnings-index+1 or index]
    local alpha=c.t>=z.at and 1 or .69
    if framedLandings[c.key] then
     local left,right=math.max(0,z.lo),math.min(960,z.hi)
     local top,bottom=z.y-z.h,z.y+5
     local color=c.t>=z.at and '#ff865c' or '#ffdd83'
     if c.t<z.at then
      local count=z.at==c.move.windows[1][1] and 1 or z.at==c.move.windows[2][1] and 2 or 3
      local mid=(left+right)/2
      for dot=1,count do rect(mid+(dot-(count+1)/2)*10-3,top-9,6,5,'#fff3aa') end
     end
     rect(left,top,right-left,2,color);rect(left,bottom-2,right-left,2,color)
     rect(left,top,2,bottom-top,color);rect(right-2,top,2,bottom-top,color)
    else
     rect(z.lo,z.y-2,z.hi-z.lo,3,z.color,alpha);rect(z.lo,z.y-z.h,2,z.h,z.color,alpha);rect(z.hi-2,z.y-z.h,2,z.h,z.color,alpha)
    end
   end
   if (c.key=='WT02' or c.key=='WT06' or c.key=='WT11') and c.move.shots then
    local ox=(c.actor and c.actor.x) or (c.body and c.body.x) or k.x
    local od=(c.dir or (c.body and c.body.dir) or 1)
    for _,sh in ipairs(c.move.shots) do
     for _,at in ipairs(sh.spawn_ticks or {}) do
      if c.t<at and at-c.t<=42 then
       for step=1,8 do
        local rx=ox+od*(step*34)
        if rx>=20 and rx<=940 then rect(rx-5,y-46,10,2,M.gold,.65) end
       end
       break
      end
     end
    end
   elseif c.key=='WT08' and c.move.windows then
    for _,win in ipairs(c.move.windows) do
     if c.t>=win[2] and c.t<win[2]+12 then
      local fade=1-(c.t-win[2])/12
      rect(q.x-54,y-18,108,8,M.water,.6*fade)
     end
    end
   end
   for _,p in ipairs(c.shots) do
    local px=p.drawX or p.x
    rect(px-9,p.y-6,18,12,p.color);rect(px-5,p.y-6,6,5,'#fff6e8')
   end
   if c.whirl and c.t>=96 and c.t<300 then
    rect(c.whirl-49,y-6,98,5,M.water,.78)
    for i=-4,4 do rect(c.whirl+i*10,y-13+math.abs(i),5,4,M.water,.69) end
   end
  end
  if not framedLandings[c.key] and c.activeZones then
   for _,z in ipairs(c.activeZones) do
    local left,right=math.max(0,z.lo),math.min(960,z.hi)
    local top,bottom=math.max(0,z.y-z.h),math.min(540,z.y+5)
    if right>left and bottom>top then rect(left,top,right-left,bottom-top,'#ff7a5244') end
   end
  end
 end
 return controller
end
