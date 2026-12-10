import assert from 'node:assert/strict';

export function installSignoraWipeFrame(source) {
  const header='modules["weekly-signora"]=function()';
  const start=source.indexOf(header);
  assert.ok(start>=0 && start===source.lastIndexOf(header),'unique weekly-signora module');
  const end=source.indexOf('\nmodules["',start+header.length);
  assert.ok(end>start,'next packed module');
  const body=source.slice(start,end);
  const survivor=[
    'local function P(s)',
    'local a=s.actors[s.active]',
    'if a and a.hp>0 then return a end',
    'for _,G in ipairs(s.actors)do if G.hp>0 then return G end end',
    'end',
  ].join('\n');
  assert.equal(body.split(survivor).length,2,'R505/R506 survivor helper');
  const old="v.deviceEnabled=w.stage~='transform'and w.phase~='clear'";
  assert.equal(body.split(old).length,2,'unique Signora device flag');
  return source.slice(0,start)+body.replace(old,"v.deviceEnabled=P(s)~=nil and w.stage~='transform'and w.phase~='clear'")+source.slice(end);
}
