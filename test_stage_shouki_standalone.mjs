import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {installShoukiArmProfiles,installShoukiArmReference,installShoukiArmController} from './native/shouki-arm-sheet.mjs';
import {installShoukiCompactPlates} from './native/shouki-compact-plates.mjs';
const [base,out]=process.argv.slice(2);
assert(base && out && !fs.existsSync(out));
const read=p=>fs.readFileSync(p,'utf8').replaceAll('\r\n','\n');
const get=id=>read(path.join(base,id+'.lua'));
const assets=JSON.parse(read('assets/shouki-giant-arms-v1.json'));
const controller=installShoukiArmController(get('MapleLogic010'),read('weekly-shouki.lua'));
const compact=read('native/shouki-compact-plate.lua');
const modules={
 MapleArt023:installShoukiArmProfiles(get('MapleArt023'),assets),
 MapleInit004:installShoukiArmReference(get('MapleInit004')),
 MapleLogic010:installShoukiCompactPlates(controller,compact),
 // For exposing the existing compositor during the offline budget tests.
 MapleView:get('MapleView'),
};
fs.mkdirSync(out,{recursive:true});
for(const [name,code] of Object.entries(modules))fs.writeFileSync(path.join(out,name+'.lua'),code);
