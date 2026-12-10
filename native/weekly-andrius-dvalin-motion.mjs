import assert from 'node:assert/strict';

function once(text, needle, label) {
  const at=text.indexOf(needle);
  assert(at>=0 && text.indexOf(needle,at+needle.length)<0,`missing or repeated ${label}`);
  return at;
}
function replace(text, from, to) {
  const at=once(text,from,from.slice(0,65));
  return text.slice(0,at)+to+text.slice(at+from.length);
}
function section(source,start,end) {
  const left=once(source,start,start),right=once(source,end,end);
  assert(right>left);
  return source.slice(left,right);
}

// MapleLogic005 owns the native bitmap grid and its packed rectangle renderer.
export function installWeeklyMotionArt(source, canonicalArt) {
  const nativeDraw='local function j(f,m,x,y,h,d,c,flip,u,at,n,pose,grid)\nlocal w=h*m.box[3]/m.box[4]';
  source=replace(source,nativeDraw,nativeDraw.replace('pose,grid)','pose,grid,overrideWidth)').replace('local w=h*','local w=overrideWidth or h*'));
  const bodyRows=section(canonicalArt,' local function bodyRow(',' local function draw(f,assetData');
  let poses=section(canonicalArt,' local poseGrids=setmetatable',' local ease=C.stygianEase');
  poses=replace(poses,'local bx,by,bw,bh=table.unpack(art.box)','local bx,by,bw,bh=art.box[1],art.box[2],art.box[3],art.box[4]');
  poses=replace(poses,
    'draw(f,cell.tile,(x1+x2)/2,bottom,bottom-top,mode,profile,flip,nil,nil,opacity,nil,x2-x1)',
    'j(f,cell.tile,(x1+x2)/2,bottom,bottom-top,mode,profile,flip,nil,nil,opacity,nil,nil,x2-x1)');
  const anchor='function C.drawAndriusWeeklyArt(f,x,y,pose,l,d,c,flip)';
  return replace(source,anchor,'do\n'+bodyRows+poses+'end\n'+anchor);
}

// Only the compositor's own immutable tile is eligible for this override.
// The weak keys let frame descriptors expire without retaining whole frames.
export function installWeeklyPoseTileBindings(source) {
  const line='j(f,cell.tile,(x1+x2)/2,bottom,bottom-top,mode,profile,flip,nil,nil,opacity,nil,nil,x2-x1)';
  source=replace(source,' local poseGrids=setmetatable'," C.nativeWeeklyPoseTiles=setmetatable({},{__mode='k'})\n local poseGrids=setmetatable");
  source=replace(source,"profile=profile or 'legacy'\n  local width=h*art.box[3]/art.box[4]",
    "profile=profile or 'legacy'\n  if mode~='rect' and not art.profiles[profile] then profile=art.profiles.h48c32 and 'h48c32' or art.profiles.h32c16 and 'h32c16' or 'legacy' end\n  local width=h*art.box[3]/art.box[4]");
  return replace(source,line,line+"\n    if mode~='rect' then C.nativeWeeklyPoseTiles[f.draws[#f.draws]]=cell.tile end");
}

export function installWeeklyPoseTileView(source) {
  const line='local function poseArt(d)\nlocal sheet=sheets[d.source]';
  assert(!source.includes('local tile=C.nativeWeeklyPoseTiles'));
  return replace(source,line,'local function poseArt(d)\nlocal tile=C.nativeWeeklyPoseTiles and C.nativeWeeklyPoseTiles[d]\nif tile then return tile end\nlocal sheet=sheets[d.source]');
}

// MapleLogic009 is already minified and includes native-only FX. Replace just two
// body draw sites and the WD03 head site; the existing areas, HUD and FX survive.
export function installWeeklyMotionControllers(source, andrius, dvalin) {
  const pulseList=source.match(/for i,at in ipairs\((\{108,138,168\})\)do if t>=at and t<at\+12 then V\(/g);
  assert.equal(pulseList?.length,1,'WA10 damage pulses changed');
  const pulseMatch=andrius.match(/local roarPulses,roarHeight=(\{108,138,168\}),390/);
  assert(pulseMatch,'WA10 canonical pulse timings changed');
  const howl=section(andrius,"  if kind=='roar' then","  if kind=='swipe' then");
  const wolfDraw="C.drawAndriusWeeklyArt(j,e.x-s.camera,e.y,Z..'-'..pose,aj,aA,Y,e.dir>0)";
  source=replace(source,wolfDraw,`if c and c.move.kind=='roar' then
 local function howlShape(t,kind)
 local ease=C.stygianEase
 local roarPulses=${pulseMatch[1]}
${howl}
 end
 local shape=howlShape(c.tick,c.move.kind)
 if shape then
  local art=C.andriusWeeklyArt[Z..'-'..pose]
  C.drawBossPose(j,art,e.x-s.camera,e.y,art.profiles.legacy.height*(aj/180),aA,Y,shape,nil,5,e.dir>0)
 else ${wolfDraw} end
else ${wolfDraw} end`);
  const bodyDraw='C.drawDvalinWeeklyArt(l,ae,af,aT,bodyH,W,v,flip)';
  const breath=section(dvalin,'  local inhale,exhale,sweep=0,0,0',"  elseif pose=='glide' or pose=='down'");
  source=replace(source,bodyDraw,`local pose,bodyX,bodyY,layer,mode,profile,ease=aT,ae,af,l,W,v,C.stygianEase
${breath}
  else ${bodyDraw} end`);
  const headDraw="C.drawDvalinWeeklyArt(l,V+(flip and 25 or -25),430,'head',115,W,v,flip)";
  const head=section(dvalin,'    local impactAge=t-90','   if expose(w) then');
  // This canonical section also closes the shared bite/breath block.
  assert(head.trimEnd().endsWith('end'));
  source=replace(source,headDraw,`if m.kind=='breath' then
 local center=V
${head.trimEnd().slice(0,-3)}
else ${headDraw} end`);
  return source;
}
