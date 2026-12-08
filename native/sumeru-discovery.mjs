import assert from 'node:assert/strict';

export function connectSumeruDiscovery(source) {
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  const changes = [
    [` local sights,tea=frame.storySightChoices,frame.storyTeaBoard`,
     ` local discovery=frame.storyDiscoveryMap
 if discovery then
  for _,card in ipairs(discovery.cards) do
   if discovery.readOnly then
    for _,method in ipairs(card.methods) do
     if method.id==card.method then add(card.label..'　'..card.where,nil,method.label);break end
    end
   elseif card.known then
    local chosen=card.method~=nil
    local label=chosen and '外す　'..card.label or card.label
    add(label,'story_discovery_pick:'..card.id,card.where)
    if chosen then
     for _,method in ipairs(card.methods) do
      local label=card.label..(method.id==card.method and '　記録済み' or '　見つけ方')
      add(label,'story_discovery_method:'..card.id..':'..method.id,method.label)
     end
    end
   else
    add('手掛かり未確認　'..card.label,nil,card.hint)
   end
  end
  if not discovery.readOnly and discovery.ready then add('三つの発見を記録する','story_discovery_confirm') end
  local title=discovery.readOnly and 'ナヒーダの絵地図' or '発見の記録　'..discovery.described..' / 3'
  return {id='sumeru-discovery',title=title,choices=choices}
 end
 local sights,tea=frame.storySightChoices,frame.storyTeaBoard`],
    [` if frame.storyNearbySight then
  local after=C.frame(s)`,
     ` if frame.storyNahidaDiscovery then
  local after=C.frame(s)
  if after.storyDiscoveryMap then
   fieldActivityOpen='sumeru-discovery'
   showActivity(after)
  elseif after.storyNahidaDiscovery and after.storyNahidaDiscovery.message then
   potionMessage=after.storyNahidaDiscovery.message;potionUntil=s.t+4
  end
 elseif frame.storyNearbySight then
  local after=C.frame(s)`],
    [`  elseif activity=='inazuma-tea' and not after.storyTeaBoard and after.storyTeaCase then
   potionMessage=after.storyTeaCase.message;potionUntil=s.t+4
  end`,
     `  elseif activity=='inazuma-tea' and not after.storyTeaBoard and after.storyTeaCase then
   potionMessage=after.storyTeaCase.message;potionUntil=s.t+4
  elseif activity=='sumeru-discovery' and not after.storyDiscoveryMap and after.storyNotice then
   potionMessage=after.storyNotice;potionUntil=s.t+4
  end`],
    [`  if workshop.fieldActivity then fieldActivityOpen=nil
  else C.action(s,workshop.close or 'story_model_close') end`,
     `  if workshop.fieldActivity then
   if workshop.station=='sumeru-discovery' then C.action(s,'story_discovery_close') end
   fieldActivityOpen=nil
  else C.action(s,workshop.close or 'story_model_close') end`],
    [` local choice=choices[workshopIndex]
 say('Info',title)`,
     ` local choice=choices[workshopIndex]
 if workshop.fieldActivity and not ui.fieldChoiceLayout then
  ui.Selection:SetAnchoredPosition(0,-ch/2+374)
  ctx.owner.object:GetChild('Use'):GetChild('Label').text='選ぶ'
  ui.fieldChoiceLayout=true
 end
 say('Info',title)`],
    [`setMenu=function(open)
 if not open and workshop then`,
     `setMenu=function(open)
 if not open and ui.fieldChoiceLayout then
  ui.Selection:SetAnchoredPosition(0,-ch/2+262)
  ctx.owner.object:GetChild('Use'):GetChild('Label').text='発動/移動'
  ui.fieldChoiceLayout=nil
 end
 if not open and workshop then`],
    [`local labels,labelCount={},0`,
     `local labels,labelCount={},0
local fireworkWindowCaption='窓辺で、家族が空を見上げる。'`],
    [`if d.kind=='text'and d.text and used<48`,
     `if d.kind=='text'and d.text and d.text~=fireworkWindowCaption and used<48`],
    [`elseif not menuOpen and frame.storyFireworkStatus and frame.storyFireworkStatus.phase then
 say('Notice',frame.storyFireworkStatus.message)`,
     `elseif not menuOpen and frame.storyFireworkStatus and frame.storyFireworkStatus.phase then
 local firework=frame.storyFireworkStatus
 say('Notice',firework.phase=='window' and fireworkWindowCaption or firework.message)`],
  ];
  for (const [before, after] of changes) {
    const anchor = before.replaceAll('\n', newline);
    assert.equal(source.split(anchor).length, 2, 'Unexpected discovery map anchor: ' + before);
    source = source.replace(anchor, after.replaceAll('\n', newline));
  }
  return source;
}
