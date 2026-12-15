"""Patch R566 base GIL into R568 Full Audio+VFX (all 100 skills, enemies, bosses, 29 regions BGM, 18 official UI VFX, Frostmoon here() fix)."""
import hashlib
import importlib.util
from pathlib import Path

ROOT = Path(r'c:\Users\tacky\Documents\genshin\outputs\maple-native-r569-release-rc1')
BASE_R566 = Path(r'c:\Users\tacky\Documents\genshin\outputs\maple-native-r566-polished\MAPLE_R566_POLISHED.gil')
OUT_LUA_GIL = ROOT / 'work' / 'r569-lua-patched.gil'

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
  local ax,ay=worldToCanvas(wx,wy)
  if _G and _G.MapleVfxPlay then
   pcall(_G.MapleVfxPlay,kind,ax,ay)
   return
  end
  local obj=ctx.owner and ctx.owner.object
  if not obj then return end
  local okC,ctrl=pcall(function() return obj:GetChild(kind) end)
  if okC and ctrl then
   pcall(function() ctrl:SetVisible(true) end)
   pcall(function() ctrl:SetAnchoredPosition(ax,ay) end)
   pcall(function() ctrl:PlayAnimation() end)
   vfxTimers[kind]=VFX_DUR[kind] or 0.9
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
     if c then c:SetAnchoredPosition(4000,4000);c:SetVisible(true);c:StopAnimation() end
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
    for name,left in pairs(vfxTimers) do
     local rem=left-dt
     if rem<=0 then
      vfxTimers[name]=nil
      pcall(function()
       local c=obj:GetChild(name)
       if c then c:SetAnchoredPosition(4000,4000);c:SetVisible(true);c:StopAnimation() end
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


def main():
    OUT_LUA_GIL.parent.mkdir(parents=True, exist_ok=True)
    raw_base = BASE_R566.read_bytes()
    _, scripts, _ = aq.parse(raw_base)
    prot_base = aq.protected(scripts[1073741882])

    story_txt = scripts[1073741863].decode('utf-8')
    mv_txt = scripts[1073741882].decode('utf-8')

    assert STORY_TARGET in story_txt, 'STORY_TARGET not found in 1073741863'
    assert MV_TARGET in mv_txt, 'MV_TARGET not found in 1073741882'
    assert HERE_META_TARGET in mv_txt, 'HERE_META_TARGET not found in 1073741882'
    assert HERE_GEO_TARGET in mv_txt, 'HERE_GEO_TARGET not found in 1073741882'

    new_story = story_txt.replace(STORY_TARGET, STORY_REPLACE, 1).encode('utf-8')
    new_mv_str = (
        mv_txt.replace(HERE_META_TARGET, HERE_META_REPLACE, 1)
        .replace(HERE_GEO_TARGET, HERE_GEO_REPLACE, 1)
        .replace(MV_TARGET, AUDIO_VFX_LUA, 1)
    )
    new_mv = new_mv_str.encode('utf-8')

    patched = aq.edit(
        raw_base,
        50,
        lambda v: aq.editscript(aq.editscript(v, 1073741863, lambda _: new_story), 1073741882, lambda _: new_mv),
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
