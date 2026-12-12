import assert from 'node:assert/strict';
import {replaceOnce} from './weekly-pose-sheet.mjs';

// R550 (on R549): the legacy (high-resolution) grids of the MapleArt scripts are dropped
// (tools/plan_legacy_alias.py makes the plan from the stage's readback).
// - profiles[L] of each dropped grid becomes {width,height,"=",T}: MapleCodec keeps the legacy size
//   (profiles.legacy.width/height, which main's code reads to size bodies and hit tops) and decodes
//   the runs, when something asks for them, from the entry's h48c32 grid T scaled to that size.
//   The object carries alias=T.
// - h48c32/h32c16 grids that were stored as a patch of a dropped legacy grid are stored on their own
//   (or as a variant of their re-encoded h48c32 sibling); they decode to the same runs.
// - The art gallery's exact page draws the alias target (h48c32) where its plan names legacy.
// The native view draws battle sprites from h64c32/h48c32/h32c16, which are unchanged.

const ALIAS_CODEC=`local p=profiles[id]
if p[3]=='=' then
local target=profile(p[4])
local sx,sy=p[1]/target.width,p[2]/target.height
local obj=setmetatable({width=p[1],height=p[2],alias=target},{__index=function(o,k)
if k~='runs' then return nil end
local runs={}
for i,r in ipairs(target.runs) do runs[i]={r[1]*sx,r[2]*sy,r[3]*sx,r[4]*sy,r[5]} end
rawset(o,'runs',runs);return runs
end})
cache[id]=obj;return obj
end
`;

export function installAliasCodec(source) {
  assert(!source.includes("p[3]=='='"));
  return replaceOnce(source,'local function profile(id)\nif cache[id] then return cache[id] end\nlocal p=profiles[id]\n',
    'local function profile(id)\nif cache[id] then return cache[id] end\n'+ALIAS_CODEC);
}

export function installGalleryFallback(source) {
  return replaceOnce(source,'local p=obj.profiles[galleryKeys[key]]\n',
    'local p=obj.profiles[galleryKeys[key]]\nif p.alias then p=p.alias end\n');
}

const record=(id)=>new RegExp(`\\nprofiles\\[${id}\\]=\\{[^\\n]*\\}(?=\\n)`,'g');
function replaceRecord(source,id,body) {
  const found=source.match(record(id));
  assert.equal(found?.length,1,String(id));
  return source.replace(record(id),()=>`\nprofiles[${id}]=${body}`);
}

// plan: tools/plan_legacy_alias.py output. Returns the scripts it changes.
export function applyLegacyAlias(src, plan) {
  const touched=new Set();
  const edit=(script,id,body)=>{src.set(script,replaceRecord(src.get(script),id,body));touched.add(script);};
  for (const [id,a] of Object.entries(plan.aliases)) {
    assert(Number.isInteger(a.width) && Number.isInteger(a.height) && Number.isInteger(a.target));
    assert(!(String(a.target) in plan.aliases));
    edit(a.script,id,`{${a.width},${a.height},"=",${a.target}}`);
  }
  for (const [id,d] of Object.entries(plan.dependents)) edit(d.script,id,d.record);
  return [...touched];
}
