import assert from 'node:assert/strict';

export function connectArtifactBag(source) {
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  const changes = [
    [`local function paintBook()`, `local function bagArtifactAction(item)
 if not item or s.paused or not (s.campaign and s.campaign.zone=='town') then return nil end
 if item.owner==0 then return 'equip' end
 if item.owner==s.active and (item.owner==1 or item.companionId==(s.companion or 'amber')) then
  return 'remove'
 end
 return nil
end
local function paintBook()`],
    [`   local item=items[hud.choice-2] or {}
   one='装備　'..tostring(item.name or item.setId or item.id or '')
   two='強化　+'..(item.enhance or 0)
   three='前・次で持ち物を切替'`, `   local item=items[hud.choice-2]
   if item then
    local parts={'花','羽','時計','杯','冠'}
    local equipped=item.owner==0 and '未装備' or
     item.owner==1 and '旅人が装備中' or
     item.companionId==(s.companion or 'amber') and '同行者が装備中' or '他の同行者が装備中'
    one=(parts[item.slot] or '聖遺物')..'　Lv'..item.itemLv..'　★'..item.rarity..'　+'..item.enhance
    local set=ctx.refs[37][item.setId]
    two=equipped..(set and '　'..set.name or '')
    local action=bagArtifactAction(item)
    if action=='equip' then
     three=s.active==1 and '決定：旅人に装備' or '決定：同行者に装備'
    elseif action=='remove' then three='決定：装備を外す'
    elseif s.paused then three='再開すると装備を変更できます'
    elseif s.campaign and s.campaign.zone~='town' then three='町で装備を変更できます'
    else three='装備中のキャラに交代して外す'
    end
   else
    one='聖遺物';two='';three=''
   end`],
    [` elseif hud.page=='bag' and hud.choice<=2 then drink(hud.choice==1 and 'small' or 'large');paintBook() end`, ` elseif hud.page=='bag' then
  if hud.choice<=2 then
   drink(hud.choice==1 and 'small' or 'large')
  else
   local item=s.inventory and s.inventory.items[hud.choice-2]
   local action=bagArtifactAction(item)
   if action and archive and archive.isReady() then C.action(s,'artifact_'..action..':'..item.id) end
  end
  paintBook()
 end`],
  ];
  for (const [before, after] of changes) {
    const anchor = before.replaceAll('\n', newline);
    assert.equal(source.split(anchor).length, 2, 'Unexpected artifact bag anchor: ' + before);
    source = source.replace(anchor, () => after.replaceAll('\n', newline));
  }
  return source;
}
