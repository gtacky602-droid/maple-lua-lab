import assert from 'node:assert/strict';

// R554: town gear controls in the native HUD (MapleView).
//
// The packed logic already has the lab's weapon module (weapon_equip / weapon_upgrade,
// weapons.lua) and the artifact +4 enhancement (artifact_upgrade, artifacts.lua), and the
// stats follow the lab formula: maxHP=(140+flower HP)*(1+HP%), ATK=(weapon+feather)*(1+%).
// Level does not add stats (DESIGN_QUEST_MASTER_V01: 装備中心の育成). Until R553 the native
// HUD had no way to reach the weapon actions or the artifact enhancement, so a quest reward
// sword could not be equipped and the starter sword could not be upgraded.
//
// This adds, inside the existing 持ち物 (bag) page and without new UI controls:
//  - Rows for the weapons the active character owns, between the two potions and the
//    artifacts (from frame.weaponView, the lab's own weapon view).
//  - Pressing 持ち物 again while the bag is open toggles 装備 / 強化 mode.
//    装備: 決定 equips the selected weapon (artifacts keep equip / remove as before).
//    強化: 決定 upgrades the selected weapon by +1 or the selected artifact by +4,
//          with the lab's costs and caps (the logic checks them; the HUD only shows them).
// Costs, caps, attack values and the stat formula are the lab's; nothing is rebalanced.
export function installGearControls(source) {
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  const edits = [
    // weapon rows for the active character, from the last drawn frame
    [`local function paintBook()`, `local function bagWeapons()
 local v,list=hud.weaponView,{}
 if v then for _,o in ipairs(v.options)do
  if o.owned and ((s.active==1 and o.traveler) or (s.active~=1 and o.partner)) then list[#list+1]=o end
 end end
 return list
end
local function weaponMine(o)
 local v=hud.weaponView
 return v and o.equippedTo==(s.active==1 and 'traveler' or v.companion)
end
local function statText(v)
 if v>=100 then return tostring(math.floor(v)) end
 return string.format('%.2f',v)
end
local function paintBook()`],
    [`  title='持ち物'
  local items=s.inventory and s.inventory.items or {}`,
     `  title='持ち物　｜　'..(hud.bagEnhance and '強化' or '装備')..'（持ち物ボタンで切替）'
  local items=s.inventory and s.inventory.items or {}
  local weapons=bagWeapons()`],
    [`   local item=items[idx-2]`, `   local item=weapons[idx-2] or items[idx-2-#weapons]`],
    [`   local item=items[hud.choice-2]
   if item then`,
     `   local weapon=weapons[hud.choice-2]
   local item=not weapon and items[hud.choice-2-#weapons]
   if weapon then
    local v=hud.weaponView
    local mine=weaponMine(weapon)
    one='武器　'..weapon.name..'　+'..weapon.level..'　ATK '..weapon.atk
    two=(mine and '装備中' or weapon.equippedTo and '他のキャラが装備中' or '未装備')..'　'..weapon.type
    if not v.editable then three='町で武器を変更・強化できます'
    elseif hud.bagEnhance then
     three=weapon.cost and ('決定：+'..(weapon.level+1)..'に強化　'..weapon.cost..'モラ　ATK '..weapon.atk..'→'..weapon.nextAtk) or '強化上限です'
    elseif mine then three='装備中　｜　持ち物ボタンで強化に切替'
    else three=s.active==1 and '決定：旅人に装備' or '決定：同行者に装備'
    end
   elseif item then`],
    [`    else three='装備中のキャラに交代して外す'
    end
   else
    one='聖遺物';two='';three=''`,
     `    else three='装備中のキャラに交代して外す'
    end
    if hud.bagEnhance and not s.paused and s.campaign and s.campaign.zone=='town' then
     local cap=({[3]=12,[4]=16,[5]=20})[item.rarity] or 0
     local nxt=item.enhance+4
     if nxt>cap then three='通常強化の上限です'
     else
      local after={};for k,x in pairs(item)do after[k]=x end;after.enhance=nxt
      three='決定：+'..nxt..'に強化　'..math.floor(nxt*200*item.rarity^2)..'モラ　'..statText(C.artifactStats(item))..'→'..statText(C.artifactStats(after))
     end
    end
   else
    one='聖遺物';two='';three=''`],
    [`local function drawFieldHUD(frame)
 paintBook()`, `local function drawFieldHUD(frame)
 hud.weaponView=frame.weaponView
 paintBook()`],
    [` hud.page=kind;hud.choice=1;hud.step=1;hud.draft={}`, ` hud.page=kind;hud.choice=1;hud.step=1;hud.draft={};hud.bagEnhance=nil`],
    [` listen(name,function()if not workshop then page(target)end end)`,
     ` listen(name,function()if workshop then return end
  if target=='bag' and hud.page=='bag' then hud.bagEnhance=not hud.bagEnhance;paintBook() else page(target) end
 end)`],
    [`  if hud.page=='bag' and idx<=2+#(s.inventory and s.inventory.items or {}) then hud.choice=idx;paintBook() end`,
     `  if hud.page=='bag' and idx<=2+#bagWeapons()+#(s.inventory and s.inventory.items or {}) then hud.choice=idx;paintBook() end`],
    [` local count=hud.page=='macro' and #skillMenu or 2+#(s.inventory and s.inventory.items or {})`,
     ` local count=hud.page=='macro' and #skillMenu or 2+#bagWeapons()+#(s.inventory and s.inventory.items or {})`],
    [`   local item=s.inventory and s.inventory.items[hud.choice-2]
   local action=bagArtifactAction(item)
   if action and archive and archive.isReady() then C.action(s,'artifact_'..action..':'..item.id) end`,
     `   local weapons=bagWeapons()
   local weapon=weapons[hud.choice-2]
   local item=not weapon and s.inventory and s.inventory.items[hud.choice-2-#weapons]
   if not (archive and archive.isReady()) then
   elseif weapon then
    s.weaponNotice=nil
    if hud.bagEnhance then C.action(s,'weapon_upgrade:'..weapon.id)
    elseif not weaponMine(weapon) then C.action(s,'weapon_equip:'..(s.active==1 and 'traveler' or 'partner')..':'..weapon.id) end
    if s.weaponNotice then potionMessage=s.weaponNotice;potionUntil=s.t+3 end
    hud.weaponView=C.frame(s).weaponView
   elseif item and hud.bagEnhance then
    C.action(s,'artifact_upgrade:'..item.id)
    potionMessage=s.inventory.message;potionUntil=s.t+3
   else
    local action=bagArtifactAction(item)
    if action then C.action(s,'artifact_'..action..':'..item.id) end
   end`],
  ];
  for (const [before, after] of edits) {
    const anchor = before.replaceAll('\n', newline);
    assert.equal(source.split(anchor).length, 2, 'Unexpected native MapleView: ' + before.split('\n')[0]);
    source = source.replace(anchor, () => after.replaceAll('\n', newline));
  }
  return source;
}
