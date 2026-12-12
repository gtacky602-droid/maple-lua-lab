import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {replaceOnce} from './weekly-pose-sheet.mjs';

// Local legend arena scenery for the packed stage (R551 on). main draws each legend arena on its
// own background (content/story-graph.json node.scenery -> scenery.js file); the packed stage
// borrowed a nearby scene for those nodes. A scene is main's assets/*-native-backgrounds.lua record:
// a 512x288 treeBits base (4,096 rectangles), the refinement patches and their count.
// - The base becomes profiles[id] and ctx.backgrounds["detail:"..file]; the patches go to
//   ctx.scenerySplits[file] and a count other than 2048 to ctx.sceneryCounts[file], as the stage's
//   own scenes are stored (MapleView background()).
// - ctx.backgrounds[file], the low tier drawn only behind the art menu, keeps the scene the node
//   drew before, so the menu costs no more than it did.
// - MapleView sceneZones gets ["story:<node>"]=file for each arena node.

// Arena groups, one build each. Regions are content/boss-arena-index.json's.
export const GROUPS={
  fontaine:['フォンテーヌ'],
  natlan:['ナタ','古の聖山','オシカ・ナタ'],
  north:['沈玉の谷','往日の海','ナド・クライ','スネージナヤ','ドーンマンポート','空の神殿','霜月'],
};

const read=(lab,file)=>fs.readFileSync(path.join(lab,file),'utf8');

function bundles(lab) {
  const scenes=new Map();
  for (const name of fs.readdirSync(path.join(lab,'assets')).filter(n=>n.endsWith('-native-backgrounds.lua'))) {
    const text=read(lab,'assets/'+name);
    for (const m of text.matchAll(/\["([^"]+)"\]=\{base=\{512,288,"treeBits","([^"]*)"\},details="([^"]*)",count=(\d+)\}/g)) {
      if (!scenes.has(m[1])) scenes.set(m[1],{file:m[1],bundle:name,base:m[2],details:m[3],count:Number(m[4])});
    }
  }
  return scenes;
}

// The legend arenas of the given regions: node, scenery key, file and the scene record.
export function legendScenes(lab, regions) {
  const arenas=JSON.parse(read(lab,'content/boss-arena-index.json'))['フィールド・地方伝説'];
  const specs=JSON.parse(read(lab,'content/field-boss-spawns.json').replace(/^﻿/,'')).fieldBosses;
  const nodes=new Map(JSON.parse(read(lab,'content/story-graph.json')).nodes.map(n=>[n.id,n]));
  const defs=new Map([...read(lab,'scenery.js').matchAll(/\n (\w+):\{file:'([^']+)'/g)].map(m=>[m[1],m[2]]));
  const scenes=bundles(lab);
  const legend=new Set(specs.filter(s=>['branchLegend','waterLegend'].includes(s.controller)).map(s=>s.node));
  const rows=[];
  for (const a of arenas) {
    if (!legend.has(a.node) || !regions.includes(a.region)) continue;
    const key=nodes.get(a.node).scenery;
    const file=defs.get(key);
    assert(file,a.node);
    const scene=scenes.get(file);
    assert(scene,file);
    rows.push({node:a.node,name:a.name,region:a.region,key,file,scene});
  }
  return rows;
}

// One chunk per scene file (several nodes may share one). ids: a free profile id per file.
// fallback: file -> the scene file the stage drew there before (for the low tier).
export function sceneryChunks(rows, ids, fallback, present) {
  const chunks=[];
  for (const file of [...new Set(rows.map(r=>r.file))]) {
    if (present.has(file)) continue;
    const {scene}=rows.find(r=>r.file===file);
    const id=ids.get(file);
    assert(Number.isInteger(id));
    const lines=[
      `assert(ctx.profiles[${id}]==nil and ctx.scenerySplits["${file}"]==nil)`,
      `ctx.profiles[${id}]={512,288,"treeBits","${scene.base}"}`,
      `ctx.scenerySplits["${file}"]="${scene.details}"`,
      ...(scene.count===2048?[]:[`ctx.sceneryCounts["${file}"]=${scene.count}`]),
      `ctx.backgrounds["${file}"]=ctx.backgrounds["${fallback.get(file)}"] or ctx.backgrounds["mondstadt-background.png"]`,
      `ctx.backgrounds["detail:${file}"]=${id}`,
    ];
    chunks.push({file,text:lines.join('\n')});
  }
  return chunks;
}

// Append chunks to a script that runs after MapleArt023 (which sets ctx.backgrounds).
export function installSceneryChunks(source, chunks) {
  const at=source.lastIndexOf('\nend');
  assert(at>0 && /^\s*end\s*$/.test(source.slice(at)));
  return source.slice(0,at)+'\n'+chunks.map(c=>c.text).join('\n')+source.slice(at);
}

export function placeSceneryChunks(scripts, chunks, ceiling) {
  const bytes=t=>Buffer.byteLength(t);
  const room=scripts.map(s=>({name:s.name,size:bytes(s.source)})).sort((a,b)=>a.size-b.size);
  const placement=new Map();
  const pending=[...chunks];
  for (const target of room) {
    let size=target.size;
    const taken=[];
    while (pending.length && size+bytes('\n'+pending[0].text)<=ceiling) { size+=bytes('\n'+pending[0].text);taken.push(pending.shift()); }
    if (taken.length) placement.set(target.name,taken);
    if (!pending.length) break;
  }
  return {placement,pending};
}

export function installSceneZones(view, rows) {
  const anchor='local sceneZones={\n';
  const added=rows.map(r=>{
    assert(!view.includes(`["story:${r.node}"]=`),r.node);
    return `["story:${r.node}"]="${r.file}",\n`;
  }).join('');
  return replaceOnce(view,anchor,anchor+added);
}
