import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {installWeeklyMotionTierArt,installWeeklyMotionTierView} from './native/weekly-motion-tiers.mjs';
const [base,out]=process.argv.slice(2);
assert(base && out && !fs.existsSync(out));
fs.mkdirSync(out,{recursive:true});
for(const [id,install] of [['MapleLogic005',installWeeklyMotionTierArt],['MapleView',installWeeklyMotionTierView]]){
 const src=fs.readFileSync(path.join(base,id+'.lua'),'utf8').replaceAll('\r\n','\n'),res=install(src);
 assert.throws(()=>install(res));
 fs.writeFileSync(path.join(out,id+'.lua'),res);
}
