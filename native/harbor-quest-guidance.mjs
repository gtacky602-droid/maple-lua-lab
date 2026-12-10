import assert from 'node:assert/strict';

// These two quests have several valid destinations. Use the actual quest state
// before the generic single-target fallback in the native Notice.
export function installHarborQuestGuidance(source) {
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  function replace(old, value) {
    const anchor = old.replaceAll('\n', newline);
    assert.equal(source.split(anchor).length, 2, 'Unexpected harbor anchor: ' + old);
    source = source.replace(anchor, value.replaceAll('\n', newline));
  }
  replace("if status=='active' and q.cave then", `if status=='active' and q.id=='liyue-market-delivery' and state.count<q.goal then
 local cargo=state.delivery
 local stops={}
 for _,p in ipairs(q.delivery.packages) do
  if not cargo.delivered[p.id] and (p.id~=q.delivery.cache.id or cargo.recovered) then
   stops[#stops+1]=p.label..'→'..p.stall
  end
 end
 if node==q.target and not cargo.recovered then
  return'objective',cargo.guardCleared and '足場に上り、車輪の荷箱のそばでZを押して回収。' or '仮置き場の見張りを倒して、足場の車輪の荷箱を回収。'
 end
 if #stops>0 then
  local notice=table.concat(stops,'、')..'。店先でZを押して荷札を選ぶ。'
  if node~=q.hub then return'travel',q.hub,'港へ戻る。'..notice end
  return'objective',notice
 end
 return'travel',q.target,'港外の仮置き場で車輪の荷箱を回収。'
end
if status=='active' and q.id=='liyue-caravan-search' then
 local count=state.count
 if count>=q.goal then
  if node==q.hub then return'report',q.closing end
  if s.storyLift then return'objective','昇降台で港へ移動中。港に着いたら北斗に報告。' end
  return'travel',q.hub,node==q.target and '詰所の奥の昇降台で港へ戻り、北斗に報告。' or '港へ戻り、北斗に報告。'
 end
 if node==q.target and count>0 then
  return'objective',count==1 and q.trail.meeting.name..'のそばでZを押して話す。' or '詰所の奥の見張りを倒し、商人の退路を開く。'
 end
 for _,clue in ipairs(q.trail.clues) do
  if node==clue.node then
   if count==0 then return'objective',clue.name..'のそばでZを押して調べる。' end
   return'objective','道の奥から石切り場の詰所へ。'..(count==1 and '待機中の商隊と話す。' or '見張りを倒す。')
  end
 end
 if node==q.hub or node==q.target then
  if count==0 then return'objective','川沿いの荷車跡か、山腹の桟道の荷札を調べる。どちらか一方で進める。' end
  return'objective','川沿いか山腹の桟道を通って詰所へ。'..(count==1 and '待機中の商隊と話す。' or '見張りを倒す。')
 end
 return'travel',q.hub,'港の広場から川沿いか山腹の桟道へ。'
end
if status=='active' and q.cave then`);
  replace("local cave=quests[questChoice].cave", "local tracked=quests[questChoice]\nlocal cave=tracked.cave or tracked.id=='liyue-market-delivery' or tracked.id=='liyue-caravan-search'");
  replace("caveHintContext=q.cave and", "caveHintContext=(q.cave or q.id=='liyue-market-delivery' or q.id=='liyue-caravan-search') and");
  replace("elseif frame.storyNearbyCave then routeText=", `elseif frame.storyNearbyParcel then routeText='Z　'..frame.storyNearbyParcel.name..'を回収する'
  elseif frame.storyNearbyClue and (frame.storyNearbyClue.id=='cart-ruts' or frame.storyNearbyClue.id=='rest-tag' or frame.storyNearbyClue.id=='caravan') then
   routeText='Z　'..(frame.storyNearbyClue.label or frame.storyNearbyClue.name..'を調べる')
  elseif frame.storyNearbyCave then routeText=`);
  return source;
}
