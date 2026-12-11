import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

// MapleCodec's '?' text form (readerVariable): basE91 pairs of 13 or 14 bits, about 1.23
// characters per byte against 1.25 for the '~' base85 form. The alphabet leaves out both quote
// marks, the dot and the backslash, as tools/scenery_encoding.py does.
const ALPHABET91=[...Array(95)].map((_,i)=>String.fromCharCode(32+i)).filter(c=>!`"'.\\`.includes(c)).join('');
assert.equal(ALPHABET91.length,91);
export function variableBytes(stream) {
  let out='?', word=0n, bits=0n;
  for (const c of stream) {
    word|=BigInt(c)<<bits; bits+=8n;
    if (bits>=14n) {
      const width=(word&8191n)>=89n?13n:14n;
      const value=Number(word&((1n<<width)-1n));
      out+=ALPHABET91[value%91]+ALPHABET91[Math.floor(value/91)];
      word>>=width; bits-=width;
    }
  }
  if (bits>0n) { const value=Number(word); out+=ALPHABET91[value%91]+ALPHABET91[Math.floor(value/91)]; }
  return out;
}

// Shared by the weekly key-pose installers (R539 on). A pose is main's
// assets/<file>-sprites-v1.json. The native view draws weekly bodies in sprite mode, which reads
// h48c32 (h64c32 is absent), and a few cards draw from h32c16 to keep the foreground budget.
// Only those two grids are stored; legacy points at the h48c32 record so a rect-mode request
// still has a grid. main's code that sizes a pose by profiles.legacy.height reads
// art.legacyHeight instead, the legacy grid height of main's asset.

export function encodeProfile(p) {
  const keys=[...new Set(p.runs.map(r=>r[4]))].sort();
  assert(keys.length>0 && keys.length<=255);
  const index=new Map(keys.map((k,i)=>[k,i+1]));
  const plane=new Uint8Array(p.width*p.height);
  for (const [x,y,w,h,c] of p.runs) {
    assert(x>=0 && y>=0 && x+w<=p.width && y+h<=p.height);
    for (let yy=y;yy<y+h;yy++) for (let xx=x;xx<x+w;xx++) plane[yy*p.width+xx]=index.get(c);
  }
  const palette=Buffer.concat(keys.map(k=>{assert.match(k,/^#[0-9a-f]{6}$/);return Buffer.from(k.slice(1),'hex');}));
  const data=zlib.deflateRawSync(Buffer.concat([palette,Buffer.from(plane)]),{level:9});
  return `{${p.width},${p.height},${keys.length},"${variableBytes(data)}"}`;
}

// One Lua chunk per pose: its profile records (h48c32, and h32c16 unless h32 is false) and its makeArt entry in ctx[table].
// files maps pose name -> asset file name. Ids count down from firstId, two per pose.
export function poseChunks(lab, table, files, firstId, {h32=true}={}) {
  assert.match(table,/^[a-z][A-Za-z]+PoseArt$/);
  const chunks=[];
  let id=firstId;
  for (const [pose,file] of Object.entries(files)) {
    assert.match(pose,/^[a-z][a-zA-Z]*$/);
    const sprite=JSON.parse(fs.readFileSync(path.join(lab,'assets',file)));
    assert.equal(sprite.box.length,4);
    const h48=id--, h32Id=id--;
    // Without h32 the h32c16 entry points at the h48c32 record as well (the body's idle quality).
    const small=h32?h32Id:h48;
    const lines=[
      `assert(profiles[${h48}]==nil and profiles[${small}]==nil)`,
      `profiles[${h48}]=${encodeProfile(sprite.profiles.h48c32)}`,
      ...(h32?[`profiles[${h32Id}]=${encodeProfile(sprite.profiles.h32c16)}`]:[]),
      `${table}.${pose}=makeArt({source=${JSON.stringify(sprite.source)},anchorX=${sprite.anchorX},box={${sprite.box.join(',')}},legacyHeight=${sprite.profiles.legacy.height}},{legacy=${h48},h48c32=${h48},h32c16=${small}})`,
    ];
    chunks.push({table,pose,text:lines.join('\n')});
  }
  return chunks;
}

// Append chunks to one MapleArt script. Chunks of several tables may share a script; each
// table is kept on ctx so later art scripts and MapleInit005 can read it.
export function installPoseProfiles(source, chunks) {
  assert(chunks.length>0);
  const at=source.lastIndexOf('\nend');
  assert(at>0 && /^\s*end\s*$/.test(source.slice(at)));
  const body=[];
  for (const table of [...new Set(chunks.map(c=>c.table))]) {
    const own=chunks.filter(c=>c.table===table);
    for (const chunk of own) assert(!source.includes(`${table}.${chunk.pose}=`));
    body.push(`do local ${table}=ctx.${table} or {}`,...own.map(c=>c.text),`ctx.${table}=${table} end`);
  }
  // Outside the MapleArt scripts (any script that runs before MapleInit005) the records reach the
  // shared profiles and makeArt through ctx.
  if (!source.includes('\nlocal art,profiles,makeArt=ctx.art,ctx.profiles,ctx.makeArt\n'))
    body.unshift(HOST_LOCALS),body.push('end');
  return source.slice(0,at)+'\n'+body.join('\n')+source.slice(at);
}

const HOST_LOCALS='do local profiles,makeArt=ctx.profiles,ctx.makeArt';
// Scripts that run after the MapleArt scripts and before MapleInit005 reads the pose tables.
export const LATE_HOSTS=/^(MapleLogic\d+|MapleInit00[0-4])$/;

// Greedy placement under a byte ceiling: the art script with the most room takes chunks first.
export function placeChunks(artScripts, chunks, ceiling) {
  const bytes=t=>Buffer.byteLength(t);
  const room=artScripts.map(s=>({name:s.name,size:bytes(s.source)})).sort((a,b)=>a.size-b.size);
  const placement=new Map();
  const pending=[...chunks];
  for (const target of room) {
    if (!pending.length) break;
    let size=target.size;
    const taken=[];
    const host=taken.length?0:bytes('\n'+HOST_LOCALS+'\nend');
    const cost=c=>host*(taken.length?0:1)+bytes('\n'+c.text)+(taken.some(t=>t.table===c.table)?0:bytes(`\ndo local ${c.table}=ctx.${c.table} or {}\nctx.${c.table}=${c.table} end`));
    while (pending.length && size+cost(pending[0])<=ceiling) { size+=cost(pending[0]);taken.push(pending.shift()); }
    if (taken.length) placement.set(target.name,taken);
  }
  return {placement,pending};
}

export function replaceOnce(source, anchor, value) {
  assert.equal(source.split(anchor).length,2,'Expected exactly one '+anchor);
  return source.replace(anchor,()=>value);
}

// The text of one packed module inside a script, edited by fn and put back.
export function editModule(source, name, fn) {
  const begin=`modules["${name}"]=function()`;
  const low=source.indexOf(begin);
  assert(low>=0 && source.indexOf(begin,low+1)<0,name);
  const next=source.indexOf('modules["',low+begin.length);
  const high=next<0?source.length:next;
  return source.slice(0,low)+fn(source.slice(low,high))+source.slice(high);
}

// MapleInit005: add the poses to the boss's art table, keeping what it already holds.
export function installPoseReference(source, anchor, table, poses) {
  assert(anchor.endsWith('}\n'));
  const added=poses.map(p=>`["${p}"]=assert(ctx.${table}.${p})`).join(',');
  return replaceOnce(source,anchor,anchor.slice(0,-2)+','+added+'}\n');
}

// ---- Stage-save room (R543 on) ----

// Remove whole profile records from one MapleArt script. Each id must be defined there once.
export function dropProfiles(source, ids) {
  let s=source;
  for (const id of ids) {
    const re=new RegExp(`\\nprofiles\\[${id}\\]=\\{[^\\n]*\\}(?=\\n)`,'g');
    const found=s.match(re);
    assert(found && found.length===1,'profile '+id);
    s=s.replace(re,'');
  }
  return s;
}

// A pose keeps only its h48c32 record: h32c16 points at it, and the h32c16 record is removed.
export function dropPoseH32(source, table, pose) {
  const re=new RegExp(`\\n${table}\\.${pose}=makeArt\\((.*)\\{legacy=(-?\\d+),h48c32=(-?\\d+),h32c16=(-?\\d+)\\}\\)`);
  const m=source.match(re);
  assert(m && m[2]===m[3] && m[4]!==m[3],table+'.'+pose);
  const s=source.replace(m[0],`\n${table}.${pose}=makeArt(${m[1]}{legacy=${m[2]},h48c32=${m[2]},h32c16=${m[2]}})`);
  return dropProfiles(s,[m[4]]);
}

// MapleInit: art[index] becomes a pose-table entry (the new first frame), for every view that
// reads it later (gallery pages, arena views); ctx.sourceArt, filled by MapleArt023, is
// re-pointed as well. The old record's profiles are dropped by the caller.
export function replaceArtSlot(index, expr) {
  return `do local old,new=art[${index}],assert(${expr});art[${index}]=new\n`
    +` for k,v in pairs(ctx.sourceArt or {}) do if v==old then ctx.sourceArt[k]=new end end end\n`;
}
