import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

function once(source,before,after){
  assert.equal(source.split(before).length,2,before);
  return source.replace(before,()=>after);
}

export function installRonovaBolts(source){
  const canonical=readFileSync(new URL('../stygian-ronova-view.lua',import.meta.url),'utf8').replaceAll('\r\n','\n');
  const helper=canonical.slice(canonical.indexOf(' local function drawBolt('),canonical.indexOf(' local function battleCues('));
  assert.ok(helper.startsWith(' local function drawBolt(') && helper.includes('G.distance2'));
  source=once(source,'local function N(s,r,c)\nlocal h=r.spec.arena\nfor i=#c.shots,1,-1 do','local function N(s,r,c)\nlocal h=r.spec.arena\nc.boltFrame=nil\nfor i=#c.shots,1,-1 do');
  const contact='G.eachContact(s,r,p.seen,function(a,o)\nreturn(c.hits[o] or 0)<2 and G.boltContact(p.x,p.y,nx,ny,p.radius,a)';
  source=once(source,contact,'c.boltFrame=c.boltFrame or {}\nc.boltFrame[#c.boltFrame+1]={p.x,p.y,nx,ny,p.radius}\n'+contact);
  const entry='local function H(d,r,c,v)';
  source=once(source,entry,helper+entry);
  const lines='else\nY(d,p.x-p.dx*4,p.y-p.dy*4,p.x+p.dx*3,p.y+p.dy*3,ap,8)\nY(d,p.x,p.y,p.x+p.dx*3,p.y+p.dy*3,E,4)\nend\nend\nv.areas={}';
  return once(source,lines,'end\nend\nfor _,segment in ipairs(c.boltFrame or {}) do drawBolt(d,segment) end\nv.areas={}');
}
