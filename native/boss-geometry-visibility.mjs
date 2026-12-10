import assert from 'node:assert/strict';

// Compiled symbol names in the R449/R451 client differ from the Web modules.
// Transform only the three rendering sites. Stage all edits before mutating the map.
function replaceOnce(source, before, after) {
  const newlineForms = ['\n', '\r\n'].map(eol => ({
    anchor:before.replaceAll('\n',eol), replacement:after.replaceAll('\n',eol)
  }));
  const count = newlineForms.reduce((n, row) => n + source.split(row.anchor).length - 1, 0);
  assert.equal(count, 1, 'Expected one packed Lua anchor: ' + before);
  const row = newlineForms.find(row => source.includes(row.anchor));
  return source.replace(row.anchor, () => row.replacement);
}

const scanBefore = `for y=C,base-1,6 do
local lx,hx
for x=lo,hi,4 do
if k(z,x,y)then lx=lx or x;hx=x end
end
if lx and hx>lx then
j(lx,y,hx-lx,6,e,A and .25 or .09,true)
j(lx,y,2,6,e,.7);j(hx,y,2,6,e,.7)
end
end
end
function G.boltContact`;
const scanAfter = `for y=C,base-1,6 do
local lx,hx
local height=math.min(6,base-y)
local middle=y+height/2
for x=lo,hi,4 do
if k(z,x,middle)then lx=lx or x;hx=x end
end
if lx then
local left,right=math.max(lo,lx-2),math.min(hi,hx+2)
local edge=math.min(2,right-left)
j(left,y,right-left,height,e,A and .25 or .09,true)
j(left,y,edge,height,e,.7);j(right-edge,y,edge,height,e,.7)
end
end
end
function G.boltContact`;

const lineBefore = `local function H(f,D,right,y,K)
for x=D,right,16 do X(f,x,y,9,3,K)end
end`;
const lineAfter = `local function H(f,D,right,y,K,clip)
for x=D,right,16 do
local width=clip and math.min(9,right-x) or 9
if width>0 then X(f,x,y,width,3,K)end
end
end`;
const roarBefore = `local aa=({swipe=72,tail=84,spin=108,leap=120,dash=108,roar=180})[m]
if c.left and aa and t<aa then
H(j,c.left,c.right,476,m=='roar'and P or T)
if m=='roar'then
B(j,c.center,355,'咆哮・上段 / 範囲外 SAFE',M)
for _,p in ipairs(spec.platforms)do if p.y<480 then H(j,p.x,p.x+p.w,p.y-3,P);B(j,p.x+p.w/2,p.y-15,'SAFE',P)end end
end
end`;
const roarAfter = `local aa=({swipe=72,tail=84,spin=108,leap=120,dash=108})[m]
if c.left and aa and t<aa then H(j,c.left,c.right,476,T) end
if m=='roar' and t<180 then
local left,right=l(c.origin-240,40,920),l(c.origin+240,40,920)
local pulse
for i,at in ipairs({108,138,168}) do if t>=at and t<at+12 then pulse=i;break end end
local edge=pulse and '#ffd2a0' or P
H(j,left,right,390,edge,true);H(j,left,right,spec.floorY-4,edge,true)
X(j,left,390,3,spec.floorY-390,edge);X(j,right-3,390,3,spec.floorY-390,edge)
B(j,c.origin,220,pulse and ('北風の咆哮 '..pulse..'/3') or '咆哮の範囲',M,15)
for _,p in ipairs(spec.platforms)do if p.y<390 then H(j,p.x,p.x+p.w,p.y-3,P);B(j,p.x+p.w/2,p.y-15,'上段は安全',P)end end
end`;

const ronovaBefore = `for _,z in ipairs(M.hazards(r,c))do
local g=z.shape
G.drawShape(d,g,z.active and E or z.judge and u or e,z.active,c.t>=(c.data.lock_ticks[1] or 0))`;
const ronovaAfter = `for _,z in ipairs(M.hazards(r,c))do
local g=z.shape
local paint=d
if c.key=='RN07' then
if g.left==r.spec.arena.left then g.left=0 else g.right=960 end
local lowerTop=g.top
g.top=0
paint=function(x,y,w,h,color,opacity,soft)
w=math.min(w,g.right-x)
if soft and y<lowerTop then
d(x,y,w,lowerTop-y,color,z.active and .10 or .05,true)
d(x,lowerTop,w,y+h-lowerTop,color,opacity,true)
else d(x,y,w,h,color,opacity,soft) end
end
end
G.drawShape(paint,g,z.active and E or z.judge and u or e,z.active,c.t>=(c.data.lock_ticks[1] or 0))`;

export function installBossGeometryVisibility(scripts) {
  const patches = [
    ['MapleLogic009', [[lineBefore, lineAfter], [roarBefore, roarAfter]]],
    ['MapleLogic012', [[scanBefore, scanAfter]]],
    ['MapleLogic013', [[ronovaBefore, ronovaAfter]]],
  ];
  const damage = scripts.get('MapleLogic009') ?? '';
  for (const anchor of [
    "elseif m=='roar'then c.left,c.right=l(c.origin-240,40,920),l(c.origin+240,40,920)",
    "for i,at in ipairs({108,138,168})do if t>=at and t<at+12 then V(s,w,c.seen[i],c.left,c.right,390,m.damage,nil,'anemo')end end",
  ]) assert.equal(damage.split(anchor).length, 2, 'Expected one unchanged roar collision anchor: '+anchor);
  const changed = patches.map(([name, edits]) => {
    const original = scripts.get(name);
    assert.equal(typeof original, 'string', 'Missing packed Lua script ' + name);
    return [name, edits.reduce((source, [before, after]) => replaceOnce(source, before, after), original)];
  });
  for (const [name, source] of changed) scripts.set(name, source);
  return changed.map(([name]) => name);
}
