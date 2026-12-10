import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {installPrimalFourOrbWings} from './native/primal-four-orb-wings.mjs';
const [base,out]=process.argv.slice(2);assert(base && out && !fs.existsSync(out));
const read=p=>fs.readFileSync(p,'utf8').replaceAll('\r\n','\n');
const apply=s=>installPrimalFourOrbWings(s,read('weekly-primal-fire.lua'),{compact:!process.argv.includes('--wings-only')});
const result=apply(read(path.join(base,'MapleLogic011.lua')));assert.throws(()=>apply(result));
fs.mkdirSync(out,{recursive:true});fs.writeFileSync(path.join(out,'MapleLogic011.lua'),result);fs.copyFileSync(path.join(base,'MapleView.lua'),path.join(out,'MapleView.lua'));
