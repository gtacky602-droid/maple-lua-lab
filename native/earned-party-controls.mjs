import assert from 'node:assert/strict';

export function connectEarnedPartyControls(source) {
  const newline=source.includes('\r\n') ? '\r\n' : '\n';
  const changes=[
    [`local locations={}
for _,node in ipairs(maps)do locations[node.id]=node.name end`,
     `local locations,partyHubs={},{}
for _,node in ipairs(maps)do locations[node.id]=node.name end
for _,node in ipairs(ctx.refs[78].nodes) do if node.hub then partyHubs[node.id]=true end end
local function partyMemberEarned(id)
 if not (s.story and s.story.active) then return true end
 for _,q in ipairs(quests) do
  local progress=q.join==id and s.story.quests[q.id]
  if progress and progress.status=='complete' then return true end
 end
 return false
end`],
    [`if status=='complete'and not q.repeatable then return'done',q.closing end
local node=story and story.active and story.node`,
     `local node=story and story.active and story.node
if status=='complete'and not q.repeatable then
 if q.join and q.join~=s.companion then
  if partyHubs[node] then return'companion',q.giver or q.name end
  return'done','拠点に戻ると、発動／移動で同行を選べます。'
 end
 return'done',q.closing
end`],
    [`if action=='report'then return'発動／移動で報告'end`,
     `if action=='report'then return'発動／移動で報告'end
if action=='companion'then return'発動／移動で'..value..'を同行に選ぶ'end`],
    [`elseif action=='accept'or action=='report'then
C.action(s,'story_'..action..':'..q.id)`,
     `elseif action=='companion'then
 C.action(s,'story_select_joined:'..q.id)
 if s.companion==q.join then questHint=value..'が同行中'end
elseif action=='accept'or action=='report'then
 C.action(s,'story_'..action..':'..q.id)`],
    [`local key=sel.id
if sel.owner=='traveler'then`,
     `local key=sel.id
if s.story and s.story.active then
 if sel.owner~='traveler' and (sel.owner~=s.companion or not partyMemberEarned(sel.owner)) then
  potionMessage='この技は加入済みの同行者を拠点で選ぶと使えます。';potionUntil=s.t+2
  return false
 end
 local active=sel.owner=='traveler' and 1 or 2
 if s.active~=active then
  C.action(s,'swap')
  if s.active~=active then return false end
 end
end
if sel.owner=='traveler'then`],
    [` ctx.owner.object:GetChild('Guide2').text='Space　ジャンプ　 Z　調べる　 V　地図　 Q　依頼　 1–8　使用'`,
     ` ctx.owner.object:GetChild('Guide2').text='Space　ジャンプ　 Z　調べる　 V　地図　 Q　依頼　 1–8　使用　 '..(wasd and 'X' or 'F')..'　交代'`],
    [`bind('KeyboardInteractKeyDown',function()if hud.wasd then attack() end end)
bind('KeyboardInteractKeyUp',function()if hud.wasd then input.attack=false;held.command=nil end end)
bind('KeyboardDropKeyDown',function()if not hud.wasd then attack() end end)
bind('KeyboardDropKeyUp',function()if not hud.wasd then input.attack=false;held.command=nil end end)`,
     `local function swapParty()
 if held.swap then return end
 held.swap=true
 if menuOpen or workshop or hud.page or s.paused then return end
 if s.active==1 and not partyMemberEarned(s.companion or 'amber') then
  potionMessage='加入後に同行者へ交代できます。';potionUntil=s.t+2
  return
 end
 local before=s.active
 C.action(s,'swap')
 if before~=s.active then
  local companion=C.frame(s).companion
  potionMessage='操作　'..(s.active==1 and '旅人' or companion.name);potionUntil=s.t+2
 end
end
bind('KeyboardInteractKeyDown',function()if hud.wasd then attack() else swapParty() end end)
bind('KeyboardInteractKeyUp',function()held.swap=nil;if hud.wasd then input.attack=false;held.command=nil end end)
bind('KeyboardDropKeyDown',function()if hud.wasd then swapParty() else attack() end end)
bind('KeyboardDropKeyUp',function()held.swap=nil;if not hud.wasd then input.attack=false;held.command=nil end end)`],
  ];
  for (const [before,after] of changes) {
    const anchor=before.replaceAll('\n',newline);
    assert.equal(source.split(anchor).length,2,'Unexpected party control anchor: '+before);
    source=source.replace(anchor,after.replaceAll('\n',newline));
  }
  return source;
}
