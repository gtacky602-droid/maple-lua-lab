import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {installShoukiCompactPlates} from './native/shouki-compact-plates.mjs';
const [base,out,fixed]=process.argv.slice(2);
assert(base && out && !fs.existsSync(out));
fs.mkdirSync(out,{recursive:true});
const read=p=>fs.readFileSync(p,'utf8').replaceAll('\r\n','\n');
let compact=read('native/shouki-compact-plate.lua');
if(fixed){
 assert(['16','20','24'].includes(fixed));
 compact=compact.replaceAll('64','32').replace('both and 20 or 24',fixed);
 if(fixed==='16')compact=compact.replace('part.profiles.h48c32','part.profiles.h32c16');
}
for(const n of fs.readdirSync(base).filter(n=>n.endsWith('.lua'))){
 const src=read(path.join(base,n));
 fs.writeFileSync(path.join(out,n),n==='MapleLogic010.lua'?installShoukiCompactPlates(src,compact):src);
}
