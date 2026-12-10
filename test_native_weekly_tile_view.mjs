import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {installWeeklyPoseTileBindings,installWeeklyPoseTileView} from './native/weekly-andrius-dvalin-motion.mjs';

const [base,out]=process.argv.slice(2);
assert(base && out && !fs.existsSync(out),'expected existing R453 motion readback and new output directory');
fs.mkdirSync(out,{recursive:true});
for (const [id,install] of [['MapleLogic005',installWeeklyPoseTileBindings],['MapleView',installWeeklyPoseTileView]]) {
 const raw=fs.readFileSync(path.join(base,id+'.lua'),'utf8').replaceAll('\r\n','\n');
 const src=install(raw);
 fs.writeFileSync(path.join(out,id+'.lua'),src);
 assert.throws(()=>install(src));
}
