import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {installRaidenArmMotion} from './native/raiden-arm-motion.mjs';

const [base,out,prepatched]=process.argv.slice(2);
assert(base && out && !fs.existsSync(out));
const read=p=>fs.readFileSync(p,'utf8').replaceAll('\r\n','\n');
const kit=prepatched || base;
const art=read(path.join(kit,'MapleLogic005.lua'));
const view=read(path.join(kit,'MapleView.lua'));
assert(art.includes('C.nativeWeeklyPoseTiles=setmetatable') && view.includes('local tile=C.nativeWeeklyPoseTiles'));
const logic=installRaidenArmMotion(read(path.join(base,'MapleLogic010.lua')),read('weekly-raiden.lua'));
fs.mkdirSync(out,{recursive:true});
// MapleView is copied only for offline instrumentation. The ship change is Logic010.
fs.writeFileSync(path.join(out,'MapleLogic010.lua'),logic);
fs.writeFileSync(path.join(out,'MapleView.lua'),view);
if (prepatched) for(const id of ['MapleLogic005','MapleLogic009'])
 fs.copyFileSync(path.join(prepatched,id+'.lua'),path.join(out,id+'.lua'));
