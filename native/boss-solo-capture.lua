-- Inside MapleView.start for the capture-only GIL. Restores fresh earned data on every selection.
local function bossCaptureSelect(index)
 local part=bossCaptureCases[index]
 if not part then return end
 local nextState=C.restore(bossCaptureSeeds[part.seed](),12)
 C.setContentLevelCap(nextState,200)
 while nextState.progression.level<part.level do
  local before=nextState.progression.level
  C.grantExp(nextState,C.expNeeded(before)-nextState.progression.xp,'quest')
  assert(nextState.progression.level>before,'capture level-up')
 end
 assert(nextState.progression.level==part.level,'capture level')
 nextState.active=1
 nextState.auto=false
 nextState.holdAllyFire=true
 nextState.paused=false
 C.enterStoryNode(nextState,part.node)
 nextState.actors[2].hp=0
 if part.kind=='stygian' then
  C.action(nextState,'stygian_start:'..part.id..':extreme:troupe')
  assert(nextState.endgameRun and nextState.endgameRun.match==part.id,'capture challenge')
 else
  local slot,spec=C.currentWeeklyBoss(nextState)
  assert(slot and spec.id==part.id and slot.primary and slot.primary.hp>0,'capture weekly')
 end
 s=nextState
 ctx.bossCaptureIndex=index
 for _,k in ipairs({'left','right','up','down','attack','jump'}) do input[k]=false;held[k]=false end
 hud.play=nil
 hud.wasd=true
 guide()
 ctx.owner.object:GetChild('Preset'):GetChild('Label').text='この場面を撮り直す'
 ctx.owner.object:GetChild('Guide2').text=string.format('%02d/23　%s　Lv%d　｜　X 次のボス　　F 攻撃　　Space 跳躍',index,part.name,part.level)
 redraw()
end
ctx.bossCaptureSelect=bossCaptureSelect
ctx.bossCaptureState=function()return ctx.bossCaptureIndex,s end
