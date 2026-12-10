import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {installWeeklyMotionArt,installWeeklyMotionControllers} from './native/weekly-andrius-dvalin-motion.mjs';

const [before,out]=process.argv.slice(2);
assert(before && out,'usage: node test_native_weekly_motion.mjs <baseline-readback> <empty-output-dir>');
assert(!fs.existsSync(out),'use a fresh output directory');
fs.mkdirSync(out,{recursive:true});
const read=name=>fs.readFileSync(name,'utf8').replaceAll('\r\n','\n');
const readModule=name=>read(path.join(before,name+'.lua'));
const installs=[
 ['MapleLogic005',source=>installWeeklyMotionArt(source,read('boss-art.lua'))],
 ['MapleLogic009',source=>installWeeklyMotionControllers(source,read('weekly-andrius.lua'),read('weekly-dvalin.lua'))],
];
for(const [name,install] of installs){
 const source=readModule(name),target=install(source);
 assert.notEqual(source,target);
 assert.throws(()=>install(target));
 fs.writeFileSync(path.join(out,name+'.lua'),target);
}
