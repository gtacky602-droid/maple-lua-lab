"""Patch R566 base GIL into R568 Full Audio+VFX (all 100 skills, enemies, bosses, 29 regions BGM, 18 official UI VFX, Frostmoon here() fix)."""
import hashlib
import importlib.util
from pathlib import Path

ROOT = Path(r'c:\Users\tacky\Documents\genshin\outputs\maple-native-r571-full-rpg')
BASE_R566 = Path(r'c:\Users\tacky\Documents\genshin\outputs\maple-native-r566-polished\MAPLE_R566_POLISHED.gil')
OUT_LUA_GIL = ROOT / 'work' / 'r571-lua-patched.gil'

spec = importlib.util.spec_from_file_location('aq', r'C:\Users\tacky\MapleRC1-QA-1214\check02\archive-quarantine-0220.py')
aq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aq)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# 1. Story helper in 1073741863
STORY_TARGET = 'function C.storyNodeName(s)\nlocal A=s.story and s.story.active and F[s.story.node]\nreturn A and A.name\nend'
STORY_REPLACE = (
    STORY_TARGET
    + '\nfunction C.storyNodeMeta(s)\nlocal A=s.story and s.story.active and F[s.story.node]\nreturn A and A.region,A and A.hub\nend'
)

# 2. P1 #4 Frostmoon child page (tier == 3) atlasUi.here() fix in MapleView (outside protected archive slice)
HERE_META_TARGET = 'if m.t==2 then for _,id in ipairs(m.ids) do'
HERE_META_REPLACE = 'if m.t==2 or m.t==3 then for _,id in ipairs(m.ids) do'
HERE_GEO_TARGET = 'if g.tier==2 then for _,p in ipairs(g.pins) do'
HERE_GEO_REPLACE = 'if g.tier==2 or g.tier==3 then for _,p in ipairs(g.pins) do'

# 3. Full Audio + 18-VFX Engine appended AFTER protected ctx.destroy line
MV_TARGET = 'ctx.destroy=function() if archive then archive.close() end end\nend'

AUDIO_VFX_LUA = r'''ctx.destroy=function() if archive then archive.close() end end
do
 local _origStart,_origUpdate=ctx.start,ctx.update

 -- All 29 regions + Field Boss + Weekly Boss verified official Miliastra BGM table {id, durationSec, volume}
 local BGM_MAP={
  ["モンド"]={10065,76,55},
  ["モンド_hub"]={10177,59,55},
  ["ドーンマンポート"]={10096,153,55},
  ["北モンド・ドーンマンポート"]={10096,153,55},
  ["翼の峰"]={10096,153,55},
  ["ドラゴンスパイン"]={10077,106,55},
  ["璃月"]={10016,100,55},
  ["層岩巨淵・地上"]={10012,194,55},
  ["層岩巨淵・地下鉱区"]={10111,247,55},
  ["沈玉の谷"]={10124,83,55},
  ["稲妻"]={10079,249,55},
  ["淵下宮"]={10121,207,55},
  ["スメール"]={10014,250,55},
  ["トゥニギの黒淵"]={10009,242,55},
  ["フォンテーヌ"]={10100,250,55},
  ["ノストイ地区"]={10102,103,55},
  ["往日の海"]={10137,107,55},
  ["ナタ"]={10017,104,55},
  ["のびのびリゾート"]={10026,94,55},
  ["オシカ・ナタ"]={10039,84,55},
  ["古の聖山"]={10045,278,55},
  ["ナド・クライ"]={10168,125,55},
  ["ナド・クライ特別地域"]={10174,104,55},
  ["ナド・クライ特別地域（仮）"]={10174,104,55},
  ["霜月"]={10172,238,55},
  ["スネージナヤ"]={10169,249,55},
  ["ノヴォキッチェヴ"]={10173,112,55},
  ["ノヴォキッチェヴ（仮構造）"]={10173,112,55},
  ["金リンゴ群島"]={10015,104,55},
  ["航路"]={10015,104,55},
  ["ヴェルーリヤ・ミラージュ"]={10006,86,55},
  ["シムランカ"]={10067,118,55},
  ["空の神殿"]={10181,131,55},
 }
 local BGM_FIELD_BOSS={10044,261,62}
 local BGM_WEEKLY_BOSS={10165,191,65}
 local BGM_DEFAULT={10177,59,55}

 -- Complete curated 2D SFX table (all verified from official Miliastra 1,718 SFX catalog)
 local SFX={
  sword1=40314, sword2=40313,
  bow=40027, spear=40275, claymore=40305,
  pyro=40040, hydro=10034, electro=40038, electroBurst=40391,
  anemo=40152, anemoBurst=40250, cryo=40048, cryoHit=40170,
  geo=40034, geoHit=40118, dendro=40078, lunar=40391,
  physHit=40192, reaction=40264, weakpoint=40225,
  enemyCast=40023, enemyHurt=20160, enemyDefeat=40170,
  bossWarn=40225, bossBreak=40250,
  playerHurt=40113, shield=40322,
  jump=30102, warp=50545, quest=50227, levelUp=50519, heal=50609, loot=50227, uiClick=40292,
 }

 -- 18 visually-curated official Miliastra UIAnimationControl VFX durations
 local VFX_DUR={
  FxPhysHit=0.38, FxPyro=0.72, FxHydro=0.64, FxElectro=0.66,
  FxAnemo=0.62, FxCryo=0.74, FxGeo=0.65, FxDendro=0.38,
  FxLunar=0.74, FxReaction=0.42, FxEnemyCast=0.56, FxBossWarn=0.90,
  FxPlayerHurt=0.80, FxShield=0.64, FxBossBreak=1.45,
  FxWarp=1.22, FxLevelUp=1.05, FxHeal=1.02,
 }
 local VFX_VIS={
  FxPhysHit={'#ffffff',96,36,0.18}, FxPyro={'#ff7838',150,72,0.32}, FxHydro={'#4fc3ff',150,72,0.32},
  FxElectro={'#c884ff',160,76,0.30}, FxAnemo={'#66f0c8',170,84,0.34}, FxCryo={'#aeeeff',150,72,0.32},
  FxGeo={'#f2c96b',150,72,0.30}, FxDendro={'#8ce66b',140,68,0.28}, FxLunar={'#d6b8ff',190,92,0.38},
  FxReaction={'#ffe066',180,88,0.34}, FxEnemyCast={'#ff5252',130,52,0.28}, FxBossWarn={'#ff3b3b',240,110,0.45},
  FxPlayerHurt={'#ff4d6d',140,68,0.28}, FxShield={'#7ce8ff',140,86,0.34}, FxBossBreak={'#ffd147',280,130,0.52},
  FxWarp={'#74d4ff',130,180,0.42}, FxLevelUp={'#ffe878',200,120,0.45}, FxHeal={'#6cf0a6',140,96,0.38},
 }

 -- Element -> {vfxName, sfxKey}
 local ELEM_MAP={
  pyro={'FxPyro','pyro'},
  hydro={'FxHydro','hydro'},
  electro={'FxElectro','electro'},
  anemo={'FxAnemo','anemo'},
  cryo={'FxCryo','cryo'},
  geo={'FxGeo','geo'},
  dendro={'FxDendro','dendro'},
  lunar={'FxLunar','lunar'},
  star={'FxLunar','electroBurst'},
  fusion={'FxLunar','reaction'},
  seven={'FxReaction','reaction'},
  physical={'FxPhysHit','physHit'},
 }

 -- Companion -> {element, basicSfx}
 local COMP_MAP={
  amber={'pyro','bow'},
  ayaka={'cryo','sword1'},
  beidou={'electro','claymore'},
  columbina={'lunar','hydro'},
  emilie={'dendro','spear'},
  kachina={'geo','spear'},
  mitya={'electro','electro'},
  wanderer={'anemo','anemo'},
 }

 local clock=0
 local sfxCd={}
 local vfxCd={}
 local vfxTimers={}
 local vfxPending={}
 local curBgmId=nil
 local prevNode=nil
 local prevLevel=nil
 local prevNumCount=0
 local prevVy=0
 local prevBossPhase=nil
 local atkFlip=false
 local hooksInstalled=false

 local dbg={bgmId=0,bgmRegion='',bgmCount=0,sfxCount=0,vfxCount=0,lastSfx=0,lastVfx='',vfxSeen={},sfxSeen={}}
 ctx.audioDebug=dbg

 local function sendBgm(cmd,asset,clipEnd,vol)
  local ok=pcall(function()
   if not (game and game.ServerSignal) then return end
   local sig=game.ServerSignal('Maple_AudioBgm')
   if not sig then return end
   sig:AddString(cmd)
   sig:AddFloat(asset or 0)
   sig:AddFloat(clipEnd or 0)
   sig:AddFloat(vol or 55)
   sig:SendSignal()
  end)
  if ok and cmd=='play' then
   dbg.bgmId=asset;dbg.bgmCount=dbg.bgmCount+1
  end
 end

 local function playSfx(key,cd)
  local id=SFX[key]
  if not id then return end
  local now=clock
  if cd and sfxCd[key] and now<sfxCd[key] then return end
  sfxCd[key]=now+(cd or 0.12)
  dbg.lastSfx=id;dbg.sfxCount=dbg.sfxCount+1;dbg.sfxSeen[key]=(dbg.sfxSeen[key] or 0)+1
  pcall(function()
   if game and game.PlayAudio2D then game.PlayAudio2D(id) end
  end)
 end

 local function worldToCanvas(wx,wy)
  local cw,ch=1600,900
  pcall(function()
   if game and game.GetUICanvasSize then
    local w,h=game.GetUICanvasSize()
    cw=tonumber(w) or cw; ch=tonumber(h) or ch
   end
  end)
  local cam=(s and s.camera) or 0
  local sx=(wx or 480)-cam
  local sy=wy or 440
  local ax=(sx-480)*cw/960
  local ay=(270-sy)*ch/540
  local maxX,maxY=cw*0.44,ch*0.42
  if ax<-maxX then ax=-maxX elseif ax>maxX then ax=maxX end
  if ay<-maxY then ay=-maxY elseif ay>maxY then ay=maxY end
  return ax,ay
 end

 local function playVfx(kind,wx,wy,cd)
  if not VFX_DUR[kind] then return end
  local now=clock
  if cd and vfxCd[kind] and now<vfxCd[kind] then return end
  vfxCd[kind]=now+(cd or 0.16)
  dbg.lastVfx=kind;dbg.vfxCount=dbg.vfxCount+1;dbg.vfxSeen[kind]=(dbg.vfxSeen[kind] or 0)+1
  local vis=VFX_VIS[kind]
  if vis and s and s.effects then
   local ex,ey=wx or 480,wy or 420
   s.effects[#s.effects+1]={x=ex,y=ey,w=vis[2],h=vis[3],color=vis[1],life=vis[4]}
   s.effects[#s.effects+1]={x=ex,y=ey-10,w=math.floor(vis[2]*0.55),h=math.floor(vis[3]*1.35),color='#ffffff',life=vis[4]*0.55}
  end
  local ax,ay=worldToCanvas(wx,wy)
  if _G and _G.MapleVfxPlay then
   pcall(_G.MapleVfxPlay,kind,ax,ay)
   return
  end
  local obj=ctx.owner and ctx.owner.object
  if not obj then return end
  local okC,ctrl=pcall(function() return obj:GetChild(kind) end)
  if okC and ctrl then
   local wasActive=false
   pcall(function() wasActive=ctrl.active and true or false end)
   if wasActive or vfxTimers[kind] then
    pcall(function() ctrl:StopAnimation() end)
    pcall(function() ctrl:SetActive(false) end)
    vfxTimers[kind]=nil
    vfxPending[kind]={ax,ay}
   else
    pcall(function() ctrl:SetAsLastSibling() end)
    pcall(function() ctrl:SetAnchoredPosition(ax,ay) end)
    pcall(function() ctrl:SetActive(true) end)
    pcall(function() ctrl:SetVisible(true) end)
    pcall(function() ctrl:PlayAnimation() end)
    vfxTimers[kind]=VFX_DUR[kind] or 0.9
   end
  end
 end

 local function actorPos(st,a)
  local ac=a or (st and st.actors and st.actors[st.active])
  if ac then return (ac.x or 480)+(ac.dir or 1)*22,(ac.y or 460)-36 end
  return 480,420
 end

 local function resolveSkillElement(a,slot)
  if type(slot)=='string' then
   local def=C and C.skillDefinitions and C.skillDefinitions[slot]
   if def and def.element and ELEM_MAP[def.element] then return def.element end
   if slot=='skill1' or slot=='skill2' or slot=='SK01' or slot=='SK02' or slot=='SK03' or slot=='SK04' then
    if a and a.id and COMP_MAP[a.id] then return COMP_MAP[a.id][1] end
    return 'anemo'
   end
   if slot=='SK06' or slot=='SK08' then return 'geo' end
   if slot=='SK16' then return 'dendro' end
   if slot=='SK18' or slot=='SK20' then return 'hydro' end
   if slot:sub(1,2)=='SK' then return 'fusion' end
  end
  if a and a.id and COMP_MAP[a.id] then return COMP_MAP[a.id][1] end
  return 'physical'
 end

 local function resolveBgm(st)
  if not st then return BGM_DEFAULT,'default' end
  local okF,frame=pcall(C.frame,st)
  if okF and frame then
   if frame.weeklyBoss then return BGM_WEEKLY_BOSS,'weeklyBoss',frame end
   if frame.fieldBoss then return BGM_FIELD_BOSS,'fieldBoss',frame end
  end
  local region,hub
  if C.storyNodeMeta then
   region,hub=C.storyNodeMeta(st)
  end
  if region=='モンド' and hub then
   return BGM_MAP['モンド_hub'],'モンド_hub',frame
  end
  if region and BGM_MAP[region] then
   return BGM_MAP[region],region,frame
  end
  return BGM_DEFAULT,region or 'default',frame
 end

 local function syncBgmAndBossPhase(st)
  local entry,tag,frame=resolveBgm(st)
  if entry and entry[1]~=curBgmId then
   curBgmId=entry[1]
   dbg.bgmRegion=tag
   sendBgm('play',entry[1],entry[2],entry[3])
  end
  -- Boss intro & phase transition / heavy warning VFX + SFX
  local bossObj=frame and (frame.weeklyBoss or frame.fieldBoss)
  local phase=bossObj and (bossObj.phase or bossObj.stage or bossObj.mode or 1)
  if phase and (not prevBossPhase or phase~=prevBossPhase) then
   playSfx('bossWarn',0.60)
   local wx,wy=actorPos(st)
   playVfx('FxBossWarn',wx,wy-40,0.80)
  end
  prevBossPhase=phase
 end

 local function installHooks()
  if hooksInstalled or not C then return end
  hooksInstalled=true

  -- 1. All 100 Player & Companion Skills (element-matched SFX + official VFX!)
  if C.attack then
   local orig=C.attack
   C.attack=function(st,a,slot,...)
    local _res=table.pack(orig(st,a,slot,...))
    if st==s and _res[1]~=false then
     local isBasic=(slot=='normal' or slot=='basic' or slot=='lightRush' or slot=='lightStab' or not slot)
     local wx,wy=actorPos(st,a)
     if isBasic then
      local comp=a and a.id and COMP_MAP[a.id]
      if comp then
       playSfx(comp[2],0.13)
       if comp[1]~='physical' and (a.id=='wanderer' or a.id=='columbina' or a.id=='mitya') then
        local em=ELEM_MAP[comp[1]]
        if em then playVfx(em[1],wx,wy,0.28) end
       end
      else
       atkFlip=not atkFlip
       playSfx(atkFlip and 'sword1' or 'sword2',0.13)
      end
     else
      local elem=resolveSkillElement(a,slot)
      local em=ELEM_MAP[elem] or ELEM_MAP.anemo
      playSfx(em[2],0.20)
      playVfx(em[1],wx,wy,0.22)
     end
    end
    return table.unpack(_res,1,_res.n)
   end
  end

  -- 2. Elemental Hit on Enemies: C.afterElementHit(s, cast, enemy, elem)
  if C.afterElementHit then
   local orig=C.afterElementHit
   C.afterElementHit=function(st,cast,enemy,elem,...)
    local _res=table.pack(orig(st,cast,enemy,elem,...))
    if st==s and enemy and elem then
     local em=ELEM_MAP[elem]
     if em then
      playVfx(em[1],enemy.x,(enemy.y or 460)-30,0.18)
     end
    end
    return table.unpack(_res,1,_res.n)
   end
  end

  -- 3. Elemental Reactions (dramatic golden reaction burst + SFX)
  if C.recordElementReaction then
   local orig=C.recordElementReaction
   C.recordElementReaction=function(st,rxn,a,target,...)
    local _res=table.pack(orig(st,rxn,a,target,...))
    if st==s then
     playSfx('reaction',0.24)
     local tx,ty=(target and target.x) or nil,(target and target.y and target.y-36) or nil
     if not tx then tx,ty=actorPos(st,a) end
     playVfx('FxReaction',tx,ty,0.26)
    end
    return table.unpack(_res,1,_res.n)
   end
  end

  -- 4. Field Boss Weakpoint Hit (weakpoint shatter SFX + golden reaction VFX)
  if C.hitFieldWeakpoint then
   local orig=C.hitFieldWeakpoint
   C.hitFieldWeakpoint=function(g,e,B,...)
    local _res=table.pack(orig(g,e,B,...))
    if _res[1] then
     playSfx('weakpoint',0.28)
     local ex,ey=(g and g.x) or 480,(g and g.y and g.y-40) or 400
     playVfx('FxReaction',ex,ey,0.28)
    end
    return table.unpack(_res,1,_res.n)
   end
  end

  -- 5. Enemy & Boss Projectile / Attack Launch (Genshin glint + launch SFX)
  if C.spawnEnemyProjectile then
   local orig=C.spawnEnemyProjectile
   C.spawnEnemyProjectile=function(st,x,y,r,J,z,...)
    local _res=table.pack(orig(st,x,y,r,J,z,...))
    if st==s then
     playSfx('enemyCast',0.26)
     playVfx('FxEnemyCast',x,y,0.34)
    end
    return table.unpack(_res,1,_res.n)
   end
  end

  -- 6. Player Hurt by Enemy / Boss (crimson hit sparks + impact SFX)
  if C.damageActor then
   local orig=C.damageActor
   C.damageActor=function(st,a,dmg,...)
    local before=a and a.hp or 0
    local _res=table.pack(orig(st,a,dmg,...))
    if st==s and a and (a.hp or 0)<before then
     playSfx('playerHurt',0.22)
     playVfx('FxPlayerHurt',a.x,(a.y or 460)-36,0.28)
    end
    return table.unpack(_res,1,_res.n)
   end
  end

  -- 7. Shield Absorb Damage (cyan barrier ring + clang SFX)
  if C.absorbDamage then
   local orig=C.absorbDamage
   C.absorbDamage=function(st,a,dmg,...)
    local _res=table.pack(orig(st,a,dmg,...))
    if st==s and a and type(dmg)=='number' and dmg>0 and type(_res[1])=='number' and _res[1]<dmg then
     playSfx('shield',0.26)
     playVfx('FxShield',a.x,(a.y or 460)-36,0.32)
    end
    return table.unpack(_res,1,_res.n)
   end
  end

  -- 8. Enemy & Boss Defeat (massive golden explosion + fanfare for Bosses!)
  if C.defeatEnemy then
   local orig=C.defeatEnemy
   C.defeatEnemy=function(st,enemy,...)
    local ex,ey=enemy and enemy.x,enemy and (enemy.y and enemy.y-30 or 420)
    local isBoss=enemy and (enemy.boss or enemy.weekly or enemy.fieldBoss or (enemy.maxHp and enemy.maxHp>=4000))
    local _res=table.pack(orig(st,enemy,...))
    if st==s then
     if isBoss then
      playSfx('bossBreak',0.40)
      playSfx('levelUp',0.50)
      playVfx('FxBossBreak',ex,ey,0.45)
     else
      playSfx('enemyDefeat',0.16)
      playVfx('FxReaction',ex,ey,0.20)
     end
    end
    return table.unpack(_res,1,_res.n)
   end
  end

  -- 9. Artifact / Loot Drop (treasure chime + golden sparkle)
  if C.dropArtifact then
   local orig=C.dropArtifact
   C.dropArtifact=function(st,ab,K,aj,x,y,...)
    local _res=table.pack(orig(st,ab,K,aj,x,y,...))
    if st==s then
     playSfx('loot',0.35)
     local lx,ly=x,y
     if not lx then lx,ly=actorPos(st) end
     playVfx('FxLevelUp',lx,ly,0.50)
    end
    return table.unpack(_res,1,_res.n)
   end
  end

  -- 10. Heal / Potion (emerald heal aura + chime)
  if C.healActor then
   local orig=C.healActor
   C.healActor=function(st,a,amount,...)
    local before=a and a.hp or 0
    local _res=table.pack(orig(st,a,amount,...))
    if st==s and a and (a.hp or 0)>before then
     playSfx('heal',0.30)
     playVfx('FxHeal',a.x,(a.y or 460)-36,0.40)
    end
    return table.unpack(_res,1,_res.n)
   end
  end

  -- 11. Quests & UI Actions
  if C.action then
   local orig=C.action
   C.action=function(st,cmd,...)
    local _res=table.pack(orig(st,cmd,...))
    if st==s and type(cmd)=='string' then
     if cmd:sub(1,13)=='story_accept:' or cmd:sub(1,12)=='story_claim:' or cmd:sub(1,13)=='story_turnin:' then
      playSfx('quest',0.28)
      local wx,wy=actorPos(st)
      playVfx('FxLevelUp',wx,wy,0.45)
     elseif cmd=='swap' then
      playSfx('uiClick',0.12)
      local ac=st.actors and st.actors[st.active]
      local comp=ac and ac.id and COMP_MAP[ac.id]
      local em=comp and ELEM_MAP[comp[1]]
      if em then
       local wx,wy=actorPos(st,ac)
       playVfx(em[1],wx,wy,0.28)
      end
     elseif cmd:sub(1,13)=='story_portal:' or cmd:sub(1,11)=='story_fast:' then
      -- handled on node change
     else
      playSfx('uiClick',0.10)
     end
    end
    return table.unpack(_res,1,_res.n)
   end
  end
 end

 ctx.start=function(...)
  installHooks()
  local obj=ctx.owner and ctx.owner.object
  if obj then
   for name in pairs(VFX_DUR) do
    pcall(function()
     local c=obj:GetChild(name)
     if c then c:StopAnimation();c:SetActive(false) end
    end)
   end
  end
  _origStart(...)
  if s then
   prevNode=s.story and s.story.node or nil
   prevLevel=s.progression and s.progression.level or nil
   prevNumCount=(s.numbers and #s.numbers) or 0
   syncBgmAndBossPhase(s)
  end
 end

 ctx.update=function(dt)
  if type(dt)=='number' and dt>0 then
   clock=clock+dt
   local obj=ctx.owner and ctx.owner.object
   if obj then
    for name,pos in pairs(vfxPending) do
     vfxPending[name]=nil
     pcall(function()
      local c=obj:GetChild(name)
      if c then
       c:SetAnchoredPosition(pos[1],pos[2])
       c:SetActive(true)
       c:SetVisible(true)
       c:PlayAnimation()
       vfxTimers[name]=VFX_DUR[name] or 0.9
      end
     end)
    end
    for name,left in pairs(vfxTimers) do
     local rem=left-dt
     if rem<=0 then
      vfxTimers[name]=nil
      pcall(function()
       local c=obj:GetChild(name)
       if c then c:StopAnimation();c:SetActive(false) end
      end)
     else
      vfxTimers[name]=rem
     end
    end
   end
  end
  _origUpdate(dt)
  if not s then return end
  -- Node warp / region BGM / boss phase
  local nodeNow=s.story and s.story.node or nil
  if nodeNow and nodeNow~=prevNode then
   if prevNode~=nil then
    playSfx('warp',0.35)
    local wx,wy=actorPos(s)
    playVfx('FxWarp',wx,wy,0.50)
   end
   prevNode=nodeNow
   prevBossPhase=nil
  end
  syncBgmAndBossPhase(s)
  -- Level up celebration
  local lvNow=s.progression and s.progression.level or nil
  if lvNow and prevLevel and lvNow>prevLevel then
   playSfx('levelUp',0.50)
   local wx,wy=actorPos(s)
   playVfx('FxLevelUp',wx,wy,0.50)
  end
  prevLevel=lvNow
  -- Jump SFX
  local a=s.actors and s.actors[s.active]
  if a and type(a.vy)=='number' then
   if a.vy<-180 and prevVy>=-180 then
    playSfx('jump',0.18)
   end
   prevVy=a.vy
  end
  -- Floating damage number -> crisp physical hit SFX + white impact flash
  local nums=s.numbers
  local nCount=nums and #nums or 0
  if nCount>prevNumCount and nums then
   local last=nums[nCount]
   if last and last.text and last.color~='#7be09b' then
    playSfx('physHit',0.12)
    playVfx('FxPhysHit',last.x,last.y,0.16)
   end
  end
  prevNumCount=nCount
 end
end
end'''



# 4. R570 UI Polish (3 live-discovered fixes) + Town Shop (hud.page == 'service')
BOOK_TITLE_TARGET = " if not hud.page then return end\n for _,key in ipairs({'Line1','Line2','Line3'})do"
BOOK_TITLE_REPLACE = (
    " if not hud.page then return end\n"
    " pcall(function() ctl('Book','Title'):SetAnchoredPosition(0, hud.page=='bag' and 126 or 116) end)\n"
    " for _,key in ipairs({'Line1','Line2','Line3'})do"
)

HUNT_BTN_TARGET = "ctx.owner.object:GetChild('Hunt'):GetChild('Label').text=hud.practiceReturn and '本編へ戻る' or '訓練場'"
HUNT_BTN_REPLACE = "ctx.owner.object:GetChild('Hunt'):GetChild('Label').text=hud.practiceReturn and '本編へ' or '訓練場'"

DAILY_MODAL_TARGET = "listen('Daily',function()\n if workshop or s.paused then return end"
DAILY_MODAL_REPLACE = "listen('Daily',function()\n if workshop or s.paused then return end\n if hud.page then page(nil) end"

SERVICE_PAINT_TARGET = """  else
  title='幻境案内'
  one='退出　｜　Escで原神のメニューを開く'
  two='ソロテストでは「挑戦を中止」から退出'
  three='ショップ　｜　商品未設定'
  end"""

SERVICE_PAINT_REPLACE = """  else
   local shopItems={
    {name='小回復薬 ×3（HP25%回復）',cost=150,kind='small',qty=3},
    {name='大回復薬 ×2（HP50%回復）',cost=300,kind='large',qty=2},
    {name='回復薬フル補充（小12・大6まで）',cost=500,kind='refill',qty=1},
    {name='幻境案内（退出方法）',cost=0,kind='guide',qty=0},
   }
   local idx=math.max(1,math.min(#shopItems,hud.choice or 1))
   local item=shopItems[idx]
   local mora=math.floor((s.progression and s.progression.mora) or 0)
   title='街ショップ・幻境案内　｜　所持 '..mora..'モラ'
   if item.kind=='guide' then
    one='退出　｜　Escで原神メニュー →「挑戦を中断する」'
    two='小回復薬 '..potionCounts.small..'　／　大回復薬 '..potionCounts.large
    three='前・次で商品切替　｜　町で回復薬を補充できます'
   else
    one=idx..'/'..#shopItems..'　'..item.name..'　—　'..item.cost..'モラ'
    two='所持：小回復薬 '..potionCounts.small..'　／　大回復薬 '..potionCounts.large
    three=(s.campaign and s.campaign.zone~='town') and '町に戻ると購入できます' or (mora>=item.cost and '決定で購入　｜　前・次で商品切替' or 'モラが足りません（必要 '..item.cost..'モラ）')
   end
  end"""

SERVICE_BROWSE_TARGET = """local function browse(direction)
 if not hud.page or hud.page=='service' then return end
 local count=hud.page=='macro' and #skillMenu or 2+#bagWeapons()+#(s.inventory and s.inventory.items or {})"""

SERVICE_BROWSE_REPLACE = """local function browse(direction)
 if not hud.page or hud.page=='help' then return end
 local count=hud.page=='service' and 4 or hud.page=='macro' and #skillMenu or 2+#bagWeapons()+#(s.inventory and s.inventory.items or {})"""

SERVICE_CONFIRM_TARGET = """  paintBook()
 end
end)"""

SERVICE_CONFIRM_REPLACE = """  paintBook()
 elseif hud.page=='service' then
  local shopItems={
   {name='小回復薬 ×3',cost=150,kind='small',qty=3},
   {name='大回復薬 ×2',cost=300,kind='large',qty=2},
   {name='回復薬フル補充',cost=500,kind='refill',qty=1},
   {name='幻境案内',cost=0,kind='guide',qty=0},
  }
  local idx=math.max(1,math.min(#shopItems,hud.choice or 1))
  local item=shopItems[idx]
  if item.kind~='guide' then
   local mora=math.floor((s.progression and s.progression.mora) or 0)
   if s.campaign and s.campaign.zone~='town' then
    potionMessage='町に戻ると購入できます'
   elseif mora<item.cost then
    potionMessage='モラが足りません（必要 '..item.cost..'モラ）'
   else
    s.progression.mora=mora-item.cost
    if item.kind=='small' then potionCounts.small=potionCounts.small+item.qty
    elseif item.kind=='large' then potionCounts.large=potionCounts.large+item.qty
    elseif item.kind=='refill' then
     potionCounts.small=math.max(potionCounts.small,12)
     potionCounts.large=math.max(potionCounts.large,6)
    end
    potionMessage='購入完了：'..item.name..'（-'..item.cost..'モラ）'
    pcall(function() if game and game.PlayAudio2D then game.PlayAudio2D(50609) end end)
   end
   potionUntil=s.t+3.5
  end
  paintBook()
 end
end)"""



# 5. R571 Core RPG Enhancements in script 1073741859
REACTION_TARGET = """if a=='geo'and(g.id~=1 or s.companion~='columbina'or s.actors[2].hp<=0)then return end
local m=s.coop and s.coop.time or s.t
e.applicationClocks=e.applicationClocks or{}
local key=tostring(g.id)..':'..(g.key or'support')
if s.coopMember then key=s.coopMember.id..':'..key end
if m<(e.applicationClocks[key] or -1)then return end
e.applicationClocks[key]=m+2.5
local b=e.aura
if b and b.expires>m and((a=='pyro'and b.element=='dendro')or(a=='dendro'and b.element=='pyro'))then
e.burning={owner=g.id,member=s.coopMember,atk=g.atk,next=m+1,remaining=4};e.aura=nil
C.recordElementReaction(s,'burning','pyro',g.id,b,e.id)
return true
end
if d[a] then
e.aura={element=a,expires=m+6,owner=g.id,ownerSlot=s.coopMember and s.coopMember.id,
companion=g.id==2 and s.companion or nil}
return true
end"""

REACTION_REPLACE = """local m=s.coop and s.coop.time or s.t
e.applicationClocks=e.applicationClocks or{}
local key=tostring(g.id)..':'..(g.key or'support')
if s.coopMember then key=s.coopMember.id..':'..key end
if m<(e.applicationClocks[key] or -1)then return end
e.applicationClocks[key]=m+2.5
local b=e.aura
local gk=type(g.key)=='string' and g.key or ''
local fullRx=(gk=='normal' or gk=='basic' or gk:sub(1,5)=='skill' or gk:sub(1,2)=='SK')
-- Hyperbloom: electro hitting bloomReady target
if fullRx and a=='electro' and e.bloomReady and e.bloomReady>m then
 e.bloomReady=nil
 C.recordElementReaction(s,'hyperbloom','dendro',g.id,b,e.id)
 C.resolveCast(s,{id=g.id,key='reaction:hyperbloom',atk=g.atk,x=e.x,y=e.y,dir=1,radial=true,range=170,limit=3,mult=1.85,element='dendro',color='#8ce66b',gain=0,reaction=true,critRate=0})
 s.effects[#s.effects+1]={x=e.x,y=e.y-35,w=240,h=80,color='#8ce66b',life=.32}
 return true
end
-- Quicken bonus (Aggravate / Spread)
if fullRx and e.quickenUntil and e.quickenUntil>m and (a=='electro' or a=='dendro') then
 local qk=a=='electro' and 'aggravate' or 'spread'
 C.recordElementReaction(s,qk,a,g.id,b,e.id)
 C.resolveCast(s,{id=g.id,key='reaction:'..qk,atk=g.atk,x=e.x,y=e.y,dir=1,radial=true,range=90,limit=1,mult=.75,element=a,color=d[a],gain=0,reaction=true,critRate=0})
end
if b and b.expires>m and b.element~=a then
 local be=b.element
 -- Burning (Pyro + Dendro)
 if (a=='pyro' and be=='dendro') or (a=='dendro' and be=='pyro') then
  e.burning={owner=g.id,member=s.coopMember,atk=g.atk,next=m+1,remaining=4};e.aura=nil
  C.recordElementReaction(s,'burning','pyro',g.id,b,e.id)
  return true
 -- Vaporize (Pyro + Hydro)
 elseif fullRx and ((a=='pyro' and be=='hydro') or (a=='hydro' and be=='pyro')) then
  local mult=(a=='hydro') and 1.15 or .75
  e.aura=nil
  C.recordElementReaction(s,'vaporize',a,g.id,b,e.id)
  C.resolveCast(s,{id=g.id,key='reaction:vaporize',atk=g.atk,x=e.x,y=e.y,dir=1,radial=true,range=110,limit=1,mult=mult,element=a,color=d[a],gain=0,reaction=true,critRate=0})
  s.effects[#s.effects+1]={x=e.x,y=e.y-35,w=200,h=70,color='#ffd27d',life=.28}
  return true
 -- Melt (Pyro + Cryo)
 elseif fullRx and ((a=='pyro' and be=='cryo') or (a=='cryo' and be=='pyro')) then
  local mult=(a=='pyro') and 1.15 or .75
  e.aura=nil
  C.recordElementReaction(s,'melt',a,g.id,b,e.id)
  C.resolveCast(s,{id=g.id,key='reaction:melt',atk=g.atk,x=e.x,y=e.y,dir=1,radial=true,range=110,limit=1,mult=mult,element=a,color=d[a],gain=0,reaction=true,critRate=0})
  s.effects[#s.effects+1]={x=e.x,y=e.y-35,w=210,h=72,color='#ffb38a',life=.28}
  return true
 -- Overload (Pyro + Electro)
 elseif fullRx and ((a=='pyro' and be=='electro') or (a=='electro' and be=='pyro')) then
  e.aura=nil
  C.recordElementReaction(s,'overload','pyro',g.id,b,e.id)
  C.resolveCast(s,{id=g.id,key='reaction:overload',atk=g.atk,x=e.x,y=e.y,dir=1,radial=true,range=155,limit=4,mult=1.35,element='pyro',color='#ff6e40',gain=0,reaction=true,critRate=0})
  s.effects[#s.effects+1]={x=e.x,y=e.y-35,w=280,h=86,color='#ff6e40',life=.34}
  return true
 -- Electro-Charged (Hydro + Electro)
 elseif fullRx and ((a=='hydro' and be=='electro') or (a=='electro' and be=='hydro')) then
  e.aura=nil
  C.recordElementReaction(s,'electro_charged','electro',g.id,b,e.id)
  C.resolveCast(s,{id=g.id,key='reaction:electro_charged',atk=g.atk,x=e.x,y=e.y,dir=1,radial=true,range=165,limit=4,mult=.95,element='electro',color='#cb9fff',gain=0,reaction=true,critRate=0})
  s.effects[#s.effects+1]={x=e.x,y=e.y-35,w=260,h=74,color='#cb9fff',life=.30}
  return true
 -- Superconduct (Cryo + Electro)
 elseif fullRx and ((a=='cryo' and be=='electro') or (a=='electro' and be=='cryo')) then
  e.aura=nil;e.superconductUntil=m+8
  C.recordElementReaction(s,'superconduct','cryo',g.id,b,e.id)
  C.resolveCast(s,{id=g.id,key='reaction:superconduct',atk=g.atk,x=e.x,y=e.y,dir=1,radial=true,range=145,limit=4,mult=.75,element='cryo',color='#b9e8ff',gain=0,reaction=true,critRate=0})
  s.effects[#s.effects+1]={x=e.x,y=e.y-35,w=250,h=72,color='#b9e8ff',life=.30}
  return true
 -- Freeze (Hydro + Cryo)
 elseif fullRx and ((a=='hydro' and be=='cryo') or (a=='cryo' and be=='hydro')) then
  e.aura=nil;e.freezeUntil=m+(e.boss and .8 or 2.2)
  C.recordElementReaction(s,'freeze','cryo',g.id,b,e.id)
  s.effects[#s.effects+1]={x=e.x,y=e.y-35,w=170,h=90,color='#a8ecff',life=.45}
  return true
 -- Bloom (Hydro + Dendro)
 elseif fullRx and ((a=='hydro' and be=='dendro') or (a=='dendro' and be=='hydro')) then
  e.aura=nil;e.bloomReady=m+6
  C.recordElementReaction(s,'bloom','dendro',g.id,b,e.id)
  C.resolveCast(s,{id=g.id,key='reaction:bloom',atk=g.atk,x=e.x,y=e.y,dir=1,radial=true,range=150,limit=4,mult=1.35,element='dendro',color='#b6da83',gain=0,reaction=true,critRate=0})
  s.effects[#s.effects+1]={x=e.x,y=e.y-35,w=250,h=78,color='#b6da83',life=.32}
  return true
 -- Quicken (Electro + Dendro)
 elseif fullRx and ((a=='electro' and be=='dendro') or (a=='dendro' and be=='electro')) then
  e.aura=nil;e.quickenUntil=m+7
  C.recordElementReaction(s,'quicken','dendro',g.id,b,e.id)
  C.resolveCast(s,{id=g.id,key='reaction:quicken',atk=g.atk,x=e.x,y=e.y,dir=1,radial=true,range=110,limit=1,mult=.75,element=a,color=d[a],gain=0,reaction=true,critRate=0})
  s.effects[#s.effects+1]={x=e.x,y=e.y-35,w=210,h=70,color='#c6f079',life=.28}
  return true
 -- Crystallize (Geo + Pyro/Hydro/Electro/Cryo)
 elseif fullRx and a=='geo' and (be=='pyro' or be=='hydro' or be=='electro' or be=='cryo') then
  e.aura=nil
  C.recordElementReaction(s,'crystallize','geo',g.id,b,e.id)
  local ac=s.actors and s.actors[g.id or s.active]
  if ac and ac.maxhp then
   local cap=math.floor(ac.maxhp*0.35)
   local add=math.floor(ac.maxhp*0.15)
   ac.waterShield=ac.waterShield or {hp=0,maxhp=cap,life=8,counters=0}
   ac.waterShield.maxhp=math.max(ac.waterShield.maxhp or cap,cap)
   ac.waterShield.hp=math.min(ac.waterShield.maxhp,(ac.waterShield.hp or 0)+add)
   ac.waterShield.life=math.max(ac.waterShield.life or 0,8)
  end
  s.effects[#s.effects+1]={x=e.x,y=e.y-35,w=180,h=80,color='#ebcb7f',life=.32}
  return true
 end
end
if d[a] then
 if a=='geo' and (g.id~=1 or s.companion~='columbina' or s.actors[2].hp<=0) then return true end
 e.aura={element=a,expires=m+6,owner=g.id,ownerSlot=s.coopMember and s.coopMember.id,
 companion=g.id==2 and s.companion or nil}
 return true
end"""

FEATHER_TARGET = "local bo=c.slot==1 and aN(bg,c.itemLv)or c.slot==2 and aN(aU,c.itemLv)or({[3]=25,[4]=12,[5]=30})[c.slot]"
FEATHER_REPLACE = "local bo=c.slot==1 and aN(bg,c.itemLv)or c.slot==2 and (aN(aU,c.itemLv)*((c.itemLv or 1)<=25 and (0.65+0.35*((c.itemLv or 1)/25)) or 1))or({[3]=25,[4]=12,[5]=30})[c.slot]"

SET_IMPRINT_TARGET = """if ad.gladiator>=2 then bi=bi+12 end
if(ad.tenacity or 0)>=2 then ax=ax+20 end
a.artifactPhysicalBonus=(ad.paleFlame or 0)>=2 and .25 or 0
a.artifactBreakBonus=(ad.deepShadow or 0)>=2 and .25 or 0
a.artifactGaugeBonus=(ad.celestialGift or 0)>=2 and 1 or 0
a.normalBonus=ad.gladiator>=4 and .2 or 0;a.skillBonus=ad.troupe>=2 and .12 or 0;a.troupe4=ad.troupe>=4
a.critRate=math.min(1,rate/100);a.setCounts=ad
if i==2 and D and not hasFlower then hp=hp+D.flower.hp end
local V=C.weaponAttack and C.weaponAttack(s,i)
if not V then V=i==1 and 4 or 3+(D and D.weapon.atk or 0)end"""

SET_IMPRINT_REPLACE = """if ad.gladiator>=2 then bi=bi+12 end
if(ad.tenacity or 0)>=2 then ax=ax+20 end
if(ad.tenacity or 0)>=4 then bi=bi+20 end
a.artifactPhysicalBonus=(ad.paleFlame or 0)>=4 and .5 or (ad.paleFlame or 0)>=2 and .25 or 0
if(ad.paleFlame or 0)>=4 then bi=bi+18 end
a.artifactBreakBonus=(ad.deepShadow or 0)>=4 and .5 or (ad.deepShadow or 0)>=2 and .25 or 0
if(ad.deepShadow or 0)>=4 then rate=rate+10 end
a.artifactGaugeBonus=(ad.celestialGift or 0)>=4 and 2 or (ad.celestialGift or 0)>=2 and 1 or 0
if(ad.celestialGift or 0)>=4 then aq=aq+20 end
-- Lightrealm Imprint Rank 0-10 bonus (every 5 stars = +1 rank: ATK+2%, CDMG+4%, Elem+2%)
local impRank=math.min(10,math.floor(stars/5))
if impRank>0 then bi=bi+impRank*2;bj=bj+impRank*4;aq=aq+impRank*2 end
a.imprintRank=impRank
a.normalBonus=ad.gladiator>=4 and .2 or 0;a.skillBonus=ad.troupe>=2 and .12 or 0;a.troupe4=ad.troupe>=4
a.critRate=math.min(1,rate/100);a.setCounts=ad
if i==2 and D and not hasFlower then hp=hp+D.flower.hp end
local V=C.weaponAttack and C.weaponAttack(s,i)
if V then bi=bi+4 end -- Weapon passive ATK+4%
if not V then V=i==1 and 4 or 3+(D and D.weapon.atk or 0)end"""

DROP_LIMIT_TARGET = """p.ground[#p.ground+1]={item=c,x=x,y=y,zone=bz or(s.campaign and s.campaign.zone or'field')}
end
C.canAttack=function(s)
I(s)
if #s.inventory.ground>=pendingAttackLimit then
s.inventory.message='未回収品が'..pendingAttackLimit..'個以上あります。回収・町で整理してから攻撃を再開します。'
return false
end
return true
end"""

DROP_LIMIT_REPLACE = """while #p.ground>=16 do
 local old=table.remove(p.ground,1)
 if old and old.item and #p.items<80 then p.items[#p.items+1]=old.item end
end
p.ground[#p.ground+1]={item=c,x=x,y=y,zone=bz or(s.campaign and s.campaign.zone or'field')}
end
C.canAttack=function(s)
I(s)
return true
end"""

DROP_FRAME_TARGET = "f.artifactAttackBlocked=#s.inventory.ground>=pendingAttackLimit"
DROP_FRAME_REPLACE = "f.artifactAttackBlocked=false"


def main():
    OUT_LUA_GIL.parent.mkdir(parents=True, exist_ok=True)
    raw_base = BASE_R566.read_bytes()
    _, scripts, _ = aq.parse(raw_base)
    prot_base = aq.protected(scripts[1073741882])

    core59_txt = scripts[1073741859].decode('utf-8')
    story_txt = scripts[1073741863].decode('utf-8')
    mv_txt = scripts[1073741882].decode('utf-8')
    for cname, ctgt in [
        ('REACTION_TARGET', REACTION_TARGET),
        ('FEATHER_TARGET', FEATHER_TARGET),
        ('SET_IMPRINT_TARGET', SET_IMPRINT_TARGET),
        ('DROP_LIMIT_TARGET', DROP_LIMIT_TARGET),
        ('DROP_FRAME_TARGET', DROP_FRAME_TARGET),
    ]:
        assert ctgt in core59_txt, f'{cname} not found in 1073741859'
    new_core59 = (
        core59_txt.replace(REACTION_TARGET, REACTION_REPLACE, 1)
        .replace(FEATHER_TARGET, FEATHER_REPLACE, 1)
        .replace(SET_IMPRINT_TARGET, SET_IMPRINT_REPLACE, 1)
        .replace(DROP_LIMIT_TARGET, DROP_LIMIT_REPLACE, 1)
        .replace(DROP_FRAME_TARGET, DROP_FRAME_REPLACE, 1)
    ).encode('utf-8')

    assert STORY_TARGET in story_txt, 'STORY_TARGET not found in 1073741863'
    assert MV_TARGET in mv_txt, 'MV_TARGET not found in 1073741882'
    assert HERE_META_TARGET in mv_txt, 'HERE_META_TARGET not found in 1073741882'
    assert HERE_GEO_TARGET in mv_txt, 'HERE_GEO_TARGET not found in 1073741882'
    for name, tgt in [
        ('BOOK_TITLE_TARGET', BOOK_TITLE_TARGET),
        ('HUNT_BTN_TARGET', HUNT_BTN_TARGET),
        ('DAILY_MODAL_TARGET', DAILY_MODAL_TARGET),
        ('SERVICE_PAINT_TARGET', SERVICE_PAINT_TARGET),
        ('SERVICE_BROWSE_TARGET', SERVICE_BROWSE_TARGET),
        ('SERVICE_CONFIRM_TARGET', SERVICE_CONFIRM_TARGET),
    ]:
        assert tgt in mv_txt, f'{name} not found in 1073741882'

    new_story = story_txt.replace(STORY_TARGET, STORY_REPLACE, 1).encode('utf-8')
    new_mv_str = (
        mv_txt.replace(HERE_META_TARGET, HERE_META_REPLACE, 1)
        .replace(HERE_GEO_TARGET, HERE_GEO_REPLACE, 1)
        .replace(BOOK_TITLE_TARGET, BOOK_TITLE_REPLACE, 1)
        .replace(HUNT_BTN_TARGET, HUNT_BTN_REPLACE, 1)
        .replace(DAILY_MODAL_TARGET, DAILY_MODAL_REPLACE, 1)
        .replace(SERVICE_PAINT_TARGET, SERVICE_PAINT_REPLACE, 1)
        .replace(SERVICE_BROWSE_TARGET, SERVICE_BROWSE_REPLACE, 1)
        .replace(SERVICE_CONFIRM_TARGET, SERVICE_CONFIRM_REPLACE, 1)
        .replace(MV_TARGET, AUDIO_VFX_LUA, 1)
    )
    new_mv = new_mv_str.encode('utf-8')

    patched = aq.edit(
        raw_base,
        50,
        lambda v: aq.editscript(
            aq.editscript(aq.editscript(v, 1073741859, lambda _: new_core59), 1073741863, lambda _: new_story),
            1073741882,
            lambda _: new_mv,
        ),
    )
    assert patched != raw_base, 'Patch had no effect!'

    _, scripts_out, _ = aq.parse(patched)
    assert scripts_out[1073741863] == new_story
    assert scripts_out[1073741882] == new_mv
    prot_out = aq.protected(scripts_out[1073741882])
    assert prot_out == prot_base, 'Protected archive mismatch after Lua patch!'
    print('PASS [Quarantine]: All archive protected slices in MapleView 100% byte-identical to R566!')

    OUT_LUA_GIL.write_bytes(patched)
    print(f'Wrote {OUT_LUA_GIL} ({len(patched)} B, sha256={sha256_bytes(patched)})')


if __name__ == '__main__':
    main()
