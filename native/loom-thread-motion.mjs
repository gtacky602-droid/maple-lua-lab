import assert from 'node:assert/strict';

function once(text,key) {
  const i=text.indexOf(key);
  assert(i>=0 && text.indexOf(key,i+key.length)<0,'Missing or repeated Loom anchor: '+key);
  return i;
}
function replace(text,key,value) {
  const i=once(text,key);
  return text.slice(0,i)+value+text.slice(i+key.length);
}
export function installLoomThreadMotion(source,canonical) {
  const first=' function loom.observe(frame,state,slot,spec,mode,profile)';
  const last='  frame.draws=draws\n end\n return loom';
  const i=once(source,first), j=source.indexOf(last,i);
  assert(j>i);
  const a=once(canonical,' local function spoolWrap('),b=once(canonical,' local ease=C.stygianEase');
  let obs=canonical.slice(a,b)+source.slice(i,j);
  const zones='  if cast then\n   for _,area in ipairs(cast.zones) do\n';
  obs=replace(obs,zones,'  local shuttleDrive={0,0}\n'+zones+
    '    if area.sourceIndex and aliveSource(slot,area) then\n'+
    '     local age=cast.tick-area.at\n'+
    '     shuttleDrive[area.sourceIndex]=age<0 and -.65*C.stygianEase(1+age/28) or 1-C.stygianEase(age/20)\n    end\n');
  // Preserve the already animated vertical column; replace the older gold jets on the other three moves.
  const start=once(obs,'     if active then\n      local phase='),end=once(obs,'     info.zones[#info.zones+1]=');
  const column=obs.slice(once(obs,'       local center=(area.left+area.right)/2\n       for stitch=0,7 do'),end);
  const columnBody=column.slice(0,column.indexOf('      end\n     end'));
  assert(columnBody.includes('center-spread-3'));
  obs=obs.slice(0,start)+"     if active and cast.move.id=='LW02' then\n      local phase=(cast.tick-area.at+1)/(area.untilTick-area.at)\n      local width,height=area.right-area.left,area.bottom-area.top\n"+columnBody+"     end\n     threadCue(threadLayer,cast.move.id,area,cast.tick)\n"+obs.slice(end);
  const old="   C.drawLoomArt(layer,part.x,part.y,broken and 'broken' or 'shuttle',mode,profile)";
  const canonicalStart=once(canonical,'   local drive=working and not broken');
  const canonicalEnd=once(canonical,'   info.shuttles[i]=');
  obs=replace(obs,old,canonical.slice(canonicalStart,canonicalEnd).trimEnd().replace('working and not broken', "slot.phase=='combat' and not broken"));
  obs=replace(obs,'  local draws,old={},frame.draws','  local threadLayer={}\n  local draws,old={},frame.draws');
  const actors='  for i=portalPrefix+1,#old do';
  obs=replace(obs,actors,'  for _,d in ipairs(threadLayer) do draws[#draws+1]=d end\n'+actors);
  return source.slice(0,i)+obs+source.slice(j);
}

