import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

export function installFarkaCross(source){
  const web=readFileSync(new URL('../stygian-farka-view.lua',import.meta.url),'utf8').replaceAll('\r\n','\n');
  const logic=readFileSync(new URL('../stygian-farka.lua',import.meta.url),'utf8').replaceAll('\r\n','\n');
  const block=(s,a,b)=>{
    const i=s.indexOf(a),j=s.indexOf(b,i+1);assert.ok(i>=0 && j>i,a);return s.slice(i,j);
  };
  const helpers=block(web,' local function crossRows(',' local function cues(');
  const forecast=block(web,'  local cross=c and','  if r.slashPreview and r.slashPreview.key');
  const chain=block(logic,"   if c.second=='FK04' and c.t==","   c.child.t=c.t-c.child.offset").replaceAll('spec.timing','j.timing');
  const beforeChain="if c.second and c.t==j.timing.chainAt then\nc.child=M.begin(s,r,c.second,c.serial,j.timing.chainAt)\nend\n";
  for(const [a,b] of [
    ["W(s,r,c)\nif c.offset>0 then O(s,r,c,'child'","W(s,r,c)\nif I=='FK04' then c.fixedFacing=true end\nif c.offset>0 then O(s,r,c,'child'"],
    ["if J=='FK01' and r.slashPreview then","if r.slashPreview and J==r.slashPreview.key then"],
    ["if not r.slashPreview and not F(r) and j.orders[r.stage][r.index]=='FK01' then","local nextKey=j.orders[r.stage][r.index]\n  if not r.slashPreview and not F(r) and (nextKey=='FK01' or nextKey=='FK04') then"],
    ["local preview=M.begin(s,r,'FK01',r.serial+1)","local preview=M.begin(s,r,nextKey,r.serial+1)"],
    [beforeChain,chain],
    ["local function ak(e,r,c,v)",helpers+"local function ak(e,r,c,v)"],
    ["if z.preview then slashOutline(e,g)","if c.key~='FK04' then\nif z.preview then slashOutline(e,g)"],
    ["ab(e,x0,y0,x1,y1,z.index==1 and fire or P,7,.95)\nend\nend\nv.areas","ab(e,x0,y0,x1,y1,z.index==1 and fire or P,7,.95)\nend\nend\nend\nv.areas"],
    ["if c then ak(F(f,s.camera),r,c,v)end\n  if r.slashPreview then","if c then ak(F(f,s.camera),r,c,v)end\n"+forecast.replace('painter(f,s.camera)','F(f,s.camera)').replace('hints.FK04','aa.FK04')+"  if r.slashPreview and r.slashPreview.key=='FK01' then"]
  ]){
    assert.equal(source.split(a).length,2,a);source=source.replace(a,()=>b);
  }
  return source;
}
