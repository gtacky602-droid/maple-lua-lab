import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {installDvalinGiantOrbMotion} from './native/dvalin-giant-orb-motion.mjs';
const [base,out]=process.argv.slice(2);assert(base && out && !fs.existsSync(out));
const read=p=>fs.readFileSync(p,'utf8').replaceAll('\r\n','\n');
const apply=s=>installDvalinGiantOrbMotion(s,read('weekly-dvalin.lua'));
const result=apply(read(path.join(base,'MapleLogic009.lua')));assert.throws(()=>apply(result));
fs.mkdirSync(out,{recursive:true});fs.writeFileSync(path.join(out,'MapleLogic009.lua'),result);fs.copyFileSync(path.join(base,'MapleView.lua'),path.join(out,'MapleView.lua'));
