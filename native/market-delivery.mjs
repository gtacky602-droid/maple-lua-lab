import assert from 'node:assert/strict';

export function enableMarketDelivery(source) {
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  const edits = [
    ['local menuOpen,setMenu=false,nil', [
      'local menuOpen,setMenu=false,nil',
      'local deliveryOpen=false',
    ].join('\n')],
    [' local run,spring=frame.storyIansan,frame.storySpringCourse', [
      ' local run,spring=frame.storyIansan,frame.storySpringCourse',
      ' local shop=frame.storyDelivery',
      ' if deliveryOpen and (not shop or shop.stocked) then',
      '  deliveryOpen=false',
      "  if workshop and workshop.station=='market-delivery' then setMenu(false) end",
      ' end',
    ].join('\n')],
    [' if run and run.panel then', [
      ' if deliveryOpen and shop then',
      "  id,title,close='market-delivery',shop.stall,'native_delivery_close'",
      '  hint=shop.feedback or shop.hint',
      '  for _,option in ipairs(shop.options) do',
      "   add(option.label,'story_deliver:'..shop.quest..':'..option.id)",
      '  end',
      ' elseif run and run.panel then',
    ].join('\n')],
    ["workshop={station=id,choices=choices,close=close,paused=(run or spring).paused}",
     "workshop={station=id,choices=choices,close=close,paused=id~='market-delivery' and (run or spring).paused}"],
    ["local function investigate()\n if not s or s.paused then return end", [
      'local function investigate()',
      ' if not s or s.paused then return end',
      ' local frame=C.frame(s)',
      ' local shop=frame.storyDelivery',
      ' if shop and not shop.stocked and #shop.options>0 then',
      '  deliveryOpen=true',
      '  showActivity(frame)',
      '  return',
      ' end',
    ].join('\n')],
    ["  local selected=workshop.choices[workshopIndex].key", [
      '  local selected=workshop.choices[workshopIndex].key',
      "  if selected=='native_delivery_close' then setMenu(false);return end",
    ].join('\n')],
    ["  C.action(s,workshop.close or 'story_model_close');showWorkshop(nil)", [
      "  if workshop.station=='market-delivery' then deliveryOpen=false",
      "  else C.action(s,workshop.close or 'story_model_close') end",
      '  showWorkshop(nil)',
    ].join('\n')],
    ["listen('Interact',function()C.action(s,'story_collect')end)", "listen('Interact',investigate)"],
    ["  elseif frame.storyNearbyContest then routeText='Z　'..frame.storyNearbyContest.label", [
      "  elseif frame.storyNearbyContest then routeText='Z　'..frame.storyNearbyContest.label",
      '  elseif frame.storyDelivery and not frame.storyDelivery.stocked and #frame.storyDelivery.options>0 then',
      "   routeText='Z　'..frame.storyDelivery.stall..'で荷札を選ぶ'",
    ].join('\n')],
  ];
  for (const [before, after] of edits) {
    const anchor = before.replaceAll('\n', newline);
    assert.equal(source.split(anchor).length, 2, 'Unexpected market delivery anchor: ' + before);
    source = source.replace(anchor, after.replaceAll('\n', newline));
  }
  return source;
}
