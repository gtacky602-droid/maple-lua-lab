import assert from 'node:assert/strict';

const options = ` local sights,tea=frame.storySightChoices,frame.storyTeaBoard
 if sights then
  for _,place in ipairs(sights) do add(place.name,'story_sight_mark:'..place.id) end
  return {id='inazuma-sight',title='綾華の案内絵図',hint=frame.storySightMessage,choices=choices}
 end
 if tea then
  for _,card in ipairs(tea.cards) do
   add((card.selected and '選択中　' or '')..card.label,'story_tea_card:'..card.id,card.detail)
  end
  if tea.ready then add('この二枚を確かめる','story_tea_confirm') end
  return {id='inazuma-tea',title='平蔵の絵札',hint=tea.feedback,choices=choices}
 end`;

export function connectInazumaActivities(source) {
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  const edits = [
    [` if shop and not shop.stocked and #shop.options>0 then`,
     options + "\n if shop and not shop.stocked and #shop.options>0 then"],
    [` C.action(s,'story_collect')
 if not s.story or not s.story.active then`,
     ` C.action(s,'story_collect')
 if frame.storyNearbySight then
  local after=C.frame(s)
  if after.storySightChoices then
   fieldActivityOpen='inazuma-sight'
   showActivity(after)
  elseif after.storySightMessage then
   potionMessage=after.storySightMessage;potionUntil=s.t+3
  end
 end
 if not s.story or not s.story.active then`],
    [`  elseif frame.storyAirflow then
   routeText='Z　調整する'`,
     `  elseif frame.storyNearbySight then
   routeText='Z　'..frame.storyNearbySight.label
  elseif frame.storyAirflow then
   routeText='Z　調整する'`],
    [`  if selected and (not workshop.paused or selected==workshop.close) then C.action(s,selected) end
  showActivity(C.frame(s,'sprite','h64c32'));return`,
     `  local activity=workshop.station
  if selected and (not workshop.paused or selected==workshop.close) then C.action(s,selected) end
  local after=C.frame(s,'sprite','h64c32')
  if activity=='inazuma-sight' and not after.storySightChoices and after.storySightMessage then
   potionMessage=after.storySightMessage;potionUntil=s.t+4
  elseif activity=='inazuma-tea' and not after.storyTeaBoard and after.storyTeaCase then
   potionMessage=after.storyTeaCase.message;potionUntil=s.t+4
  end
  showActivity(after);return`],
  ];
  for (const [before,after] of edits) {
    const anchor=before.replaceAll('\n',newline);
    assert.equal(source.split(anchor).length,2,'Unexpected field activity anchor: '+before);
    source=source.replace(anchor,after.replaceAll('\n',newline));
  }
  return source;
}
