import assert from 'node:assert/strict';

export function installQuarryWharfGuidance(source) {
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  function replaceOnce(before, after) {
    const anchor = before.replaceAll('\n', newline);
    assert.equal(source.split(anchor).length, 2, 'Missing or ambiguous native guidance: ' + before);
    source = source.replace(anchor, after.replaceAll('\n', newline));
  }

  const activeCave = "if status=='active' and q.cave then";
  replaceOnce(activeCave, `if status=='active' and q.id=='liyue-market-opening' and state.count<q.goal then
 if node~=q.target then
  local path=node=='liyue-quarry-post' and '詰所の上段にある門へ。' or '港の昇降台で詰所へ。上段の門から保管区画に入る。'
  return'travel',q.target,path
 end
 if s.railTrip then
  return'objective',s.railTrip.release and '荷車が分岐まで走行中。到着すると足場が下りる。' or '荷車を港へ搬送中。到着したら帰路の門へ。'
 end
 if state.count==0 then return'objective','足場を二段上り、荷車の留め具のそばでZを押す。' end
 if state.count==1 then return'objective','分岐の奥に現れた石切り場の番人を倒す。' end
 return'objective','線路の分岐にあるレバーのそばでZを押し、荷車を港へ送り出す。'
end
if status=='active' and q.id=='beidou-join' and state.recovered and state.count<q.goal then
 local wharf=q.recovery.node
 if node~=wharf then return'travel',wharf,'港から南十字の荷受け場へ。' end
 local left={}
 for _,item in ipairs(q.cargo) do
  if not state.recovered[item.id] then left[#left+1]=item.name end
 end
 if #left==0 then return'objective','帰りの桟橋を塞ぐ魔物を退ける。' end
 return'objective',table.concat(left,'、')..'を回収。荷物の見張りを倒し、そばでZを押す。'
end
` + activeCave);
  replaceOnce("local cave=tracked.cave or", "local cave=tracked.id=='liyue-market-opening' or tracked.id=='beidou-join' or tracked.cave or");
  replaceOnce("caveHintContext=(q.cave or", "caveHintContext=(q.id=='liyue-market-opening' or q.id=='beidou-join' or q.cave or");
  replaceOnce("elseif frame.storyNearbyCave then routeText=", `elseif frame.storyNearbyCargo and s.story.node=='liyue-crux-wharf' then
   local cargo=frame.storyNearbyCargo
   routeText=cargo.guarded and cargo.name..'の見張りを倒す' or 'Z　'..cargo.name..'を回収する'
  elseif frame.storyNearbyClue and (frame.storyNearbyClue.id=='cart-latch' or frame.storyNearbyClue.id=='market-switch') then
   routeText='Z　'..frame.storyNearbyClue.label
  elseif frame.storyNearbyCave then routeText=`);
  return source;
}
