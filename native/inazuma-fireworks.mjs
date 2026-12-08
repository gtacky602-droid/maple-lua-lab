import assert from 'node:assert/strict';

export function connectInazumaFireworks(source) {
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  const changes = [
    [` local sights,tea=frame.storySightChoices,frame.storyTeaBoard`,
     ` local fireworks=frame.storyFireworkDesign
 if fireworks then
  for _,option in ipairs(fireworks.colors) do
   add('色　'..option.label..(fireworks.color==option.id and '　選択中' or ''),'story_firework_select:color:'..option.id)
  end
  for _,option in ipairs(fireworks.shapes) do
   add('形　'..option.label..(fireworks.shape==option.id and '　選択中' or ''),'story_firework_select:shape:'..option.id)
  end
  add('選んだ花火を打ち上げる','story_collect')
  return {id='inazuma-firework',title='花火の色と形',hint='色と形を選び、試し絵を見てから打ち上げます。',choices=choices}
 end
 local sights,tea=frame.storySightChoices,frame.storyTeaBoard`],
    [`elseif not menuOpen and frame.storyAirflow then`,
     `elseif not menuOpen and frame.storyFireworkStatus and frame.storyFireworkStatus.phase then
 say('Notice',frame.storyFireworkStatus.message)
elseif not menuOpen and frame.storyAirflow then`],
  ];
  for (const [before, after] of changes) {
    const anchor = before.replaceAll('\n', newline);
    assert.equal(source.split(anchor).length, 2, 'Unexpected fireworks anchor: ' + before);
    source = source.replace(anchor, after.replaceAll('\n', newline));
  }
  return source;
}
