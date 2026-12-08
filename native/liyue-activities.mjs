import assert from 'node:assert/strict';

const activities = `local fieldActivityOpen=nil
local function fieldActivity(frame)
 local shop,meal,plan,stone=frame.storyDelivery,frame.storyCooking,frame.storyConstruction,frame.storyStone
 local choices={}
 local function add(label,key,hint)
  choices[#choices+1]={label=label,key=key,hint=hint}
 end
 if shop and not shop.stocked and #shop.options>0 then
  for _,option in ipairs(shop.options) do
   add(option.label,'story_deliver:'..shop.quest..':'..option.id)
  end
  return {id='market-delivery',title=shop.stall,hint=shop.feedback or shop.hint,choices=choices}
 end
 if plan and not plan.paused then
  for _,option in ipairs(plan.plans) do
   add(option.name,'story_construction_plan:'..plan.quest..':'..option.id,option.description)
  end
  return {id='construction',title='施工案を選ぶ',choices=choices}
 end
 if stone and stone.mural and not stone.solved and not stone.paused then
  for _,tile in ipairs(stone.tiles) do add(tile.label,'story_stone_tile:'..stone.id..':'..tile.id) end
  local hint=stone.notice or '壁画には、山で石を切り出し、街道を経て、港で石を組み上げる職人たちが描かれています。'
  return {id='stone',title='職人の壁画　'..stone.sequence..' / '..stone.total,hint=hint,choices=choices}
 end
 if meal and meal.choosing and not meal.paused then
  for _,flavor in ipairs(meal.flavors) do add(flavor.label,'story_cook:'..meal.quest..':'..flavor.id) end
  return {id='cooking',title='香菱の屋台',hint='試作する味を選ぶ',choices=choices}
 end
 if meal and meal.price and (meal.canBuy or meal.canEat) then
  if meal.canBuy then add('購入　'..meal.price..'モラ','story_buy_meal:'..meal.quest) end
  if meal.canEat then add('食べる','story_eat_meal:'..meal.quest) end
  local hint=meal.meal..'　所持 '..meal.stock..' / '..meal.capacity
  return {id='meal-stall',title='香菱の屋台',hint=hint,choices=choices}
 end
end`;

export function connectLiyueActivities(source) {
  const lf = source.includes('\r\n') ? '\r\n' : '\n';
  const edits = [
    ['local deliveryOpen=false',activities],
    [` local shop=frame.storyDelivery
 if deliveryOpen and (not shop or shop.stocked) then
  deliveryOpen=false
  if workshop and workshop.station=='market-delivery' then setMenu(false) end
 end`, ` local activity=fieldActivity(frame)
 if fieldActivityOpen and (not activity or activity.id~=fieldActivityOpen) then
  fieldActivityOpen=nil
  if workshop and workshop.fieldActivity then setMenu(false) end
 end`],
    [` if deliveryOpen and shop then
  id,title,close='market-delivery',shop.stall,'native_delivery_close'
  hint=shop.feedback or shop.hint
  for _,option in ipairs(shop.options) do
   add(option.label,'story_deliver:'..shop.quest..':'..option.id)
  end`, ` if fieldActivityOpen and activity then
  id,title,hint,close=activity.id,activity.title,activity.hint,'native_field_activity_close'
  choices=activity.choices`],
    ["workshop={station=id,choices=choices,close=close,paused=id~='market-delivery' and (run or spring).paused}",
     "workshop={station=id,choices=choices,close=close,fieldActivity=fieldActivityOpen~=nil,paused=not fieldActivityOpen and (run or spring).paused}"],
    [` local shop=frame.storyDelivery
 if shop and not shop.stocked and #shop.options>0 then
  deliveryOpen=true
  showActivity(frame)
  return
 end`, ` local activity=fieldActivity(frame)
 if activity then
  fieldActivityOpen=activity.id
  showActivity(frame)
  return
 end`],
    ["if selected=='native_delivery_close' then setMenu(false);return end",
     "if selected=='native_field_activity_close' then setMenu(false);return end"],
    ["if workshop.station=='market-delivery' then deliveryOpen=false",
     "if workshop.fieldActivity then fieldActivityOpen=nil"],
    [`  elseif frame.storyDelivery and not frame.storyDelivery.stocked and #frame.storyDelivery.options>0 then
   routeText='Z　'..frame.storyDelivery.stall..'で荷札を選ぶ'`,
     `  elseif activity then routeText='Z　'..activity.title..(activity.id=='market-delivery' and 'で荷札を選ぶ' or '')`],
    ["  local portal, voyage, lift = frame.storyNearbyPortal, frame.voyage, frame.storyLift",
     "  local portal, voyage, lift = frame.storyNearbyPortal, frame.voyage, frame.storyLift\n  local activity=fieldActivity(frame)"],
  ];
  for (const [oldValue, newValue] of edits) {
    const anchor=oldValue.replaceAll('\n',lf);
    assert.equal(source.split(anchor).length,2,'Unexpected field activity anchor: '+oldValue);
    source=source.replace(anchor,newValue.replaceAll('\n',lf));
  }
  return source;
}
