import assert from 'node:assert/strict';

// Use the story action for fast travel in the native map and quest menu.
export function respectTravelRules(source) {
  const lineBreak = source.includes('\r\n') ? '\r\n' : '\n';
  const edits = [
    ["local function questStep()",
     "local function tryWarp(destination)\n if not (s.story and s.story.active) then return false,'本編で地図を開いてください。' end\n s.storyNotice=nil\n C.action(s,'story_fast:'..destination)\n return s.story.node==destination,s.storyNotice\nend\nlocal function questStep()"],
    ["if action=='travel'then return'発動／移動で「'..(locations[value] or value)..'」へ'end",
     "if action=='travel'then return'目的地「'..(locations[value] or value)..'」　Mで地図、Zで近くの入口'end"],
    ["if action=='travel'then\nif not s.campaign then C.action(s,'campaign')end\nC.enterStoryNode(s,value)",
     "if action=='travel'then\nlocal ok,notice=tryWarp(value)\nif not ok then questHint=(notice or '徒歩か舟で移動してください。')..'　Mで地図'end"],
    ["elseif section=='map'then\nif not s.campaign then C.action(s,'campaign')end\nC.enterStoryNode(s,maps[selectedMap].id)",
     "elseif section=='map'then\n if not hud.picked then return end\n local ok,notice=tryWarp(hud.picked[4])\n if ok then hud.travelNotice=nil;setMenu(false)\n else hud.travelNotice=notice or '徒歩か舟で移動してください。' end"],
    ["write('Atlas','Place',p[3]..'　Lv.'..p[6]..(#roads>0 and '　→　'..roads[(page-1)%#roads+1]..'　'..((page-1)%#roads+1)..'/'..#roads or ''))",
     "write('Atlas','Place',hud.travelNotice or (p[3]..'　Lv.'..p[6]..(#roads>0 and '　→　'..roads[(page-1)%#roads+1]..'　'..((page-1)%#roads+1)..'/'..#roads or '')))"],
    ["if hud.picked and hud.region~=0 then use();setMenu(false)end",
     "if hud.picked and hud.region~=0 then use()end"],
    ["hud.region=i;hud.hoverPin=nil;hud.picked=nil;hud.mobPage=1;hud.roadPage=1",
     "hud.region=i;hud.hoverPin=nil;hud.picked=nil;hud.travelNotice=nil;hud.mobPage=1;hud.roadPage=1"],
    ["hud.picked=p;hud.mobPage=1;ctl('Atlas','Travel'):SetVisible(true)",
     "hud.picked=p;hud.travelNotice=nil;hud.mobPage=1;ctl('Atlas','Travel'):SetVisible(true)"],
    ["if target=='map' then hud.region=0;hud.picked=nil;hud.hoverPin=nil end",
     "if target=='map' then hud.region=0;hud.picked=nil;hud.hoverPin=nil;hud.travelNotice=nil end"],
    ["section='map';setMenu(true)end);listen('Art'",
     "hud.travelNotice=nil;section='map';setMenu(true)end);listen('Art'"],
  ];
  for (const [oldText, newText] of edits) {
    const anchor = oldText.replaceAll('\n', lineBreak);
    assert.equal(source.split(anchor).length, 2, 'Unexpected MapleView source: ' + oldText);
    source = source.replace(anchor, newText.replaceAll('\n', lineBreak));
  }
  return source;
}
