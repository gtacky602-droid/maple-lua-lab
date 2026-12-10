import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {installShoukiArmProfiles,installShoukiArmReference,installShoukiArmController} from './native/shouki-arm-sheet.mjs';
const [base,out]=process.argv.slice(2);
assert(base && out && !fs.existsSync(out),'supply baseline readback and a new output folder');
const read=name=>fs.readFileSync(name,'utf8').replaceAll('\r\n','\n');
const art=JSON.parse(read('assets/shouki-giant-arms-v1.json'));
const installs=[['MapleArt023',s=>installShoukiArmProfiles(s,art)],['MapleInit004',installShoukiArmReference],
 ['MapleLogic010',s=>installShoukiArmController(s,read('weekly-shouki.lua'))]];
fs.mkdirSync(out,{recursive:true});
for(const [name,patch] of installs){
 const before=read(path.join(base,name+'.lua')),after=patch(before);
 assert.throws(()=>patch(after));
 fs.writeFileSync(path.join(out,name+'.lua'),after);
}
