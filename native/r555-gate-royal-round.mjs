import assert from 'node:assert/strict';
import {poseChunks} from './weekly-pose-sheet.mjs';
import {GATE_POSES} from './r549-gate-royal-redraw.mjs';

// 扉に通ずる対局 king and queen redrawn in the game's shapes (main, v3): the order-57 round king with a
// white belly and the order-58 slim queen in a long flared dress, nine cells each. R549 already installed
// the royal pose code (royalPose/kingStep/queenStep, drawn at art.legacyHeight on the sole line) and the
// 18 records of the v2 sheets in ctx.gateRoyalPoseArt (ids -46001 down, two per pose, h48c32 only). This
// diff keeps the code, the ids and the places of the records and swaps each pose's record for the v3
// one: the profile line and the makeArt line (source, anchorX, box, legacyHeight). The idle heights
// become king 136 px and queen 180 px (crown tip to sole), against the 88 px traveler.

const camel=p=>p.replace(/-([a-z])/g,(_,x)=>x.toUpperCase());
export const GATE_ROUND_VERSION=3;
export const gateRoundFiles=()=>Object.fromEntries(GATE_POSES.map(p=>{
  const [who,pose]=p.split('-');
  return [camel(p),`gate-${who}-weekly-${pose}-sprites-v${GATE_ROUND_VERSION}.json`];
}));
// Same table, first id and order as r549's gateRoyalChunks, so every pose keeps its ids.
export const gateRoundChunks=lab=>poseChunks(lab,'gateRoyalPoseArt',gateRoundFiles(),-46001,{h32:false});

const escape=s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');

// Replace one installed pose record (assert, profile, makeArt lines) by the chunk with the same ids.
export function swapPoseRecord(source, chunk) {
  const [check,profile,make]=chunk.text.split('\n');
  const id=Number(/profiles\[(-\d+)\]=/.exec(profile)[1]);
  assert.equal(check,`assert(profiles[${id}]==nil and profiles[${id}]==nil)`);
  const re=new RegExp(escape(check)+'\\nprofiles\\['+id+'\\]=\\{[^\\n]*\\}\\n'
    +escape(chunk.table+'.'+chunk.pose)+'=makeArt\\(\\{source="gate-[a-z]+-weekly-poses-source-v2\\.png",[^\\n]*'
    +escape(`{legacy=${id},h48c32=${id},h32c16=${id}})`)+'(?=\\n)','g');
  const found=source.match(re);
  assert(found && found.length===1,chunk.pose);
  return source.replace(re,()=>[check,profile,make].join('\n'));
}

// Swap all 18 records; returns the edited sources by script name.
export function installGateRound(sources, chunks) {
  assert.equal(chunks.length,18);
  const out=new Map(sources);
  for (const chunk of chunks) {
    const holder=[...out.keys()].filter(n=>out.get(n).includes(`\n${chunk.table}.${chunk.pose}=makeArt(`));
    assert.equal(holder.length,1,chunk.pose);
    out.set(holder[0],swapPoseRecord(out.get(holder[0]),chunk));
  }
  for (const [name,text] of out) assert(!/gate-(king|queen)-weekly-poses-source-v2\.png/.test(text),name);
  return out;
}
