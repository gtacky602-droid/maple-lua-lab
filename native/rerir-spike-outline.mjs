import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

function replaceOnce(source, anchor, replacement) {
  assert.equal(source.split(anchor).length,2,'Expected one Rerir projectile anchor');
  return source.replace(anchor,()=>replacement);
}

// Reuse the same Lua painter that the shared lab loads. Combat lives in another module.
export function installRerirSpikeOutline(source) {
  const web=readFileSync(new URL('../stygian-rerir-view.lua',import.meta.url),'utf8');
  const helper=web.match(/local function spike\(rect,p\)[\s\S]*?(?=local function shots\()/g);
  assert.equal(helper?.length,1);
  const head='local function T(d,av,T,J)\nfor _,aa in ipairs(av)do';
  const original="g(d,p.x-p.dx*4,p.y-p.dy*4,p.x+p.dx*3,p.y+p.dy*3,az,8)\ng(d,p.x,p.y,p.x+p.dx*4,p.y+p.dy*4,F,4)";
  return replaceOnce(replaceOnce(source,head,helper[0]+head),original,'spike(d,p)');
}
