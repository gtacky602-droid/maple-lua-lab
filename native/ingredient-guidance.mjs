import assert from 'node:assert/strict';

// The meal's turn-in is in the harbor, but the three ingredients can be
// collected in any order. The native Notice and its travel button share this step.
export function installIngredientGuidance(source) {
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  function replace(before, after) {
    const anchor = before.replaceAll('\n', newline);
    assert.equal(source.split(anchor).length, 2, 'Missing or ambiguous ingredient guidance: ' + before);
    source = source.replace(anchor, after.replaceAll('\n', newline));
  }

  const cave = "if status=='active' and q.cave then";
  replace(cave, `if status=='active' and q.cooking and state.cooking and state.count<q.goal then
 local nextItem
 for _,item in ipairs(q.cooking.ingredients) do
  if not state.cooking.gathered[item.id] then
   if item.node==node then
    local hint=item.approachHint or (item.id=='herb' and '西の低い足場から二段目へ上がる')
    local approach=hint and hint..'。' or ''
    return'objective',approach..item.name..'のそばでZを押して採集する。'
   end
   nextItem=nextItem or item
  end
 end
 if nextItem then return'travel',nextItem.node,nextItem.name..'を採集する。' end
 if node~=q.hub then return'travel',q.hub,'食材がそろった。港で香菱と料理を試作する。' end
 local stall=ctx.refs[63].stall(s,q)
 local place=stall==q.cooking.marketStall and '市が立った広場の屋台' or '港の西側の屋台'
 return'objective',place..'でZを押し、味を選んで試作する。'
end
` + cave);
  replace("local cave=tracked.id==", "local cave=tracked.cooking or tracked.id==");
  replace("caveHintContext=(q.id==", "caveHintContext=(q.cooking or q.id==");
  replace("elseif frame.storyNearbyCave then routeText=", `elseif frame.storyNearbyIngredient then routeText='Z　'..frame.storyNearbyIngredient.name..'を採集する'
  elseif frame.storyNearbyCave then routeText=`);
  return source;
}
