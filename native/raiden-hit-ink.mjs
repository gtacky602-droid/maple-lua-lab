import assert from 'node:assert/strict';

// Raiden WR01-04/06/07/15 and the flower dome (main #517, 7e0f70c4).
// - WR01-04/07 (weapon casts) outline the exact box area() tests, from 60 ticks before
//   each window; arm casts keep their whole-tell outline and their strokes.
// - WR06's low wave under the shades is outlined with the same box attack() uses, until
//   the true body is found.
// - Every protection-dome mark stays inside inDome's ellipse.
// - WR15: the cut resolves on the first tick of its window only. The packed cut (its own
//   40-stripe design, not main's 34 marks) kept the attack colour #ffe3fc for the whole
//   window; it now uses it on that tick only. The stripes keep their active thickness for
//   the rest of the window, in the packed cut's own afterimage colour (dark #583c8b).
// Packed names used below: aF=area, bj=deal, H=rect, aB=edge, O=purple, dark.
export function installRaidenHitInk(source){
 const begin='modules["weekly-raiden"]=function()';
 const low=source.indexOf(begin);
 assert(low>=0 && source.indexOf(begin,low+1)<0);
 const next=source.indexOf('modules["',low+begin.length);
 const high=next<0?source.length:next;
 let s=source.slice(low,high);
 for(const added of ['shadeWave','local arm=']) assert(!s.includes(added),added);
 for(const known of [
  "local O,P,dark='#bd9afa','#f4e9ff','#583c8b'\n",
  'local function aF(s,w,spec,c,i,b)\n',
  'function z.observe(f,s,w,spec,bl,al)\n',
  'local y=spec.floorY\n'
 ]) assert.equal(s.split(known).length,2,known);
 function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
 once('local function bj(s,w,spec,c,i,a,x)\n','local function shadeWave(y) return {lo=156,hi=804,y=y,h=57} end\nlocal function bj(s,w,spec,c,i,a,x)\n');
 once('aF(s,w,spec,c,i,{lo=156,hi=804,y=y,h=57})\n','aF(s,w,spec,c,i,shadeWave(y))\n');
 once("  if c.id~='WR10' and c.id~='WR11' and c.id~='WR13' then return end\n  local active=c.t>=at\n",
  "  -- The outline is the exact box area() tests. Arm casts show it for the whole tell;\n"
  +"  -- the weapon casts and WR06's low wave show it from 60 ticks before the window.\n"
  +"  local arm=c.id=='WR10' or c.id=='WR11' or c.id=='WR13'\n"
  +"  local active=c.t>=at\n"
  +"  if not arm and c.t<at-60 then return end\n");
 once("  paint(left,bottom-2,right-left,2,ink,alpha)\n  if c.key=='WR11' then\n",
  "  paint(left,bottom-2,right-left,2,ink,alpha)\n  if not arm then return end\n  if c.key=='WR11' then\n");
 once('b.warnings[#b.warnings+1]={lo=W.b.lo,hi=W.b.hi,y=W.b.y,h=W.b.h,starts=W.at}\nend\nif c and c.posts and c.t<486 then\n',
  'b.warnings[#b.warnings+1]={lo=W.b.lo,hi=W.b.hi,y=W.b.y,h=W.b.h,starts=W.at}\nend\n'
  +"if c and c.id=='WR06' and not c.downUntil then\n"
  +"-- The low wave under the shades: same box as attack(), gone once the true body is found.\n"
  +"for _,win in ipairs(c.move.windows)do\nif c.t<win[2] then drawArmReach(f,s,c,shadeWave(y),win[1])end\nend\nend\n"
  +'if c and c.posts and c.t<486 then\n');
 once("aB(x-r,y-4,r*2,'#b6f6eb')\nfor i=0,24 do\nlocal aS=math.pi*i/24\nH(x+r*math.cos(aS)-5,y-126*math.sin(aS)-6,10,7,'#b6f6eb')\nend\n",
  "-- Every mark's outer corner lies on inDome's ellipse (the rim and the top mark sit\n"
  +"-- 1px inside), so the marked dome is never larger than the protected one.\n"
  +"aB(x-r+1,y-4,r*2-2,'#b6f6eb')\nfor i=0,24 do\nlocal aS=math.pi*i/24\n"
  +"local h=math.max(126*math.sin(aS),7)\n"
  +"local half=r*math.sqrt(math.max(0,1-(h/126)^2))\n"
  +"if half<5 then H(x-5,y-h+1,10,7,'#b6f6eb')\n"
  +"else H(i<12 and x+half-10 or x-half,y-h,10,7,'#b6f6eb') end\nend\n");
 once("    local active=c.t>=window[1] and c.t<window[2]\n    local thickness=active and 14 or c.t<window[1] and 3 or 5\n",
  "    -- The cut resolves on the first tick of its window: attack colour on that tick only.\n"
  +"    local active=c.t==window[1]\n"
  +"    local thickness=c.t>=window[1] and c.t<window[2] and 14 or c.t<window[1] and 3 or 5\n");
 return source.slice(0,low)+s+source.slice(high);
}
