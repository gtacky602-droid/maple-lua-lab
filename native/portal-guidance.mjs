import assert from 'node:assert/strict';

// Use the story frame's nearby gate and voyage data for native field guidance.
export function showPortalGuidance(source) {
  const lineBreak = source.includes('\r\n') ? '\r\n' : '\n';
  const edits = [
    [
      " if hud.location and hud.location~=location then hud.arrivalUntil=s.t+2.2;hud.Arrival.text='◆　'..location..'　◆' end\n hud.Arrival:SetVisible((hud.arrivalUntil or 0)>s.t)",
      ` if hud.location and hud.location~=location then hud.arrivalUntil=s.t+2.2 end
 local routeText
 if not (menuOpen or workshop or hud.page) then
  local portal, voyage, lift = frame.storyNearbyPortal, frame.voyage, frame.storyLift
  if (hud.arrivalUntil or 0)>s.t then
   routeText='◆　'..location..'　◆'
  elseif portal and portal.automaticArrival then
   routeText='着岸　'..portal.name
  elseif portal and portal.available then
   routeText=(hud.wasd and 'W' or '↑')..'　'..portal.name
  elseif voyage and voyage.seconds>0 then
   routeText=voyage.destinationName..'まで　あと'..math.ceil(voyage.seconds)..'秒'
  elseif lift and lift.remaining>0 then
   routeText=lift.destination..'まで　あと'..math.ceil(lift.remaining)..'秒'
  elseif portal and portal.reason then
   routeText=portal.name..'　｜　'..portal.reason
  end
 end
 if routeText and hud.routeText~=routeText then hud.Arrival.text=routeText;hud.routeText=routeText end
 hud.Arrival:SetVisible(routeText~=nil)`
    ],
    ["Mで地図、Zで近くの入口'end", "Vで地図、門のそばで進む'end"],
    ["..'　Mで地図'end", "..'　Vで地図'end"],
  ];
  for (const [oldText, newText] of edits) {
    const anchor = oldText.replaceAll('\n', lineBreak);
    assert.equal(source.split(anchor).length, 2, 'Unexpected MapleView source: ' + oldText);
    source = source.replace(anchor, newText.replaceAll('\n', lineBreak));
  }
  return source;
}
