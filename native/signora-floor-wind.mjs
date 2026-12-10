import assert from 'node:assert/strict';

function replaceOnce(source, anchor, replacement) {
  assert.equal(source.split(anchor).length, 2, 'Unique Signora art anchor: ' + anchor);
  return source.replace(anchor, () => replacement);
}

export function installSignoraFloorWind(source, canonical) {
  const begin = 'modules["weekly-signora"]=function()';
  const start = source.indexOf(begin);
  assert.ok(start >= 0 && start === source.lastIndexOf(begin));
  const end = source.indexOf('\nmodules["', start + begin.length);
  assert.ok(end > start);
  let section = source.slice(start, end);
  const artStart = canonical.indexOf(' local function iceEdge(');
  const artEnd = canonical.indexOf(' function controller.observe(',artStart);
  assert.ok(artStart >= 0 && artEnd > artStart);
  const art = canonical.slice(artStart, artEnd);
  const signature = section.match(/function \w+\.observe\(f,s,w,spec,[^\n]+/);
  assert.ok(signature);
  section = replaceOnce(section, signature[0], art + signature[0]);

  // The packed foreground compositor emits opaque runs, even for translucent Web fills.
  // Keep the Web fill and substitute four edges only in the two packed floor effects.
  const fill = "J(b.lo,b.y-b.h,b.hi-b.lo,b.h,by.active and '#ff875c' or '#ffe3a8',by.active and .38 or .19)";
  const outline = [
    "if c.id=='WS07' or c.id=='WS14' then",
    "local color=by.active and '#ff875c' or '#ffe3a8'",
    "J(b.lo,b.y-b.h,b.hi-b.lo,2,color)",
    "J(b.lo,b.y-2,b.hi-b.lo,2,color)",
    "J(b.lo,b.y-b.h,2,b.h,color)",
    "J(b.hi-2,b.y-b.h,2,b.h,color)",
    "else",fill,"end",
  ].join('\n');
  section = replaceOnce(section,fill,outline);

  const afterBounds = "if c.id=='WS04'and c.t>=117";
  section = replaceOnce(section,afterBounds,[
    "if c.id=='WS07' then for _,warn in ipairs(ao(c,true)) do iceEdge(J,warn.shape,warn.active) end",
    "elseif c.id=='WS14' then windRoute(J,c) end",
    afterBounds,
  ].join('\n'));
  const oldWind = [
    'local x=c.twister or(c.t<144 and c.tornadoStart or c.t<264 and c.tornadoEnd or c.tornadoStart)',
    'for i=1,5 do', 'local as=math.sin(c.t*.14+i)*(c.twister and 7 or 26)',
    "J(x-38+as,c.floor-i*19,76,7,i%2==0 and'#f9a66a'or'#ec684d')", 'end',
  ].join('\n');
  section = replaceOnce(section,oldWind,'windBody(J,c)');
  return source.slice(0,start)+section+source.slice(end);
}
