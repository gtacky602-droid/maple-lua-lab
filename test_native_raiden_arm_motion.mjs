import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {installWeeklyMotionArt,installWeeklyMotionControllers,installWeeklyPoseTileBindings,installWeeklyPoseTileView} from './native/weekly-andrius-dvalin-motion.mjs';
import {installShoukiArmController} from './native/shouki-arm-sheet.mjs';
import {installRaidenArmMotion} from './native/raiden-arm-motion.mjs';

const [base,out,geometry]=process.argv.slice(2);
assert(base && out && !fs.existsSync(out),'supply baseline readback and fresh output folder');
const read=file=>fs.readFileSync(file,'utf8').replaceAll('\r\n','\n');
const orig=id=>read(path.join(base,id+'.lua'));
const installArt=s=>installWeeklyMotionArt(s,read('boss-art.lua'));
const installRaiden=s=>installRaidenArmMotion(s,read('weekly-raiden.lua'));
const installShouki=s=>installShoukiArmController(s,read('weekly-shouki.lua'));
const controller=orig('MapleLogic010');
assert.equal(installRaiden(installShouki(controller)),installShouki(installRaiden(controller)));
assert.throws(()=>installRaiden(installRaiden(controller)));
if (geometry) {
 const {installBossGeometryVisibility}=await import(pathToFileURL(path.resolve(geometry)));
 const ids=['MapleLogic005','MapleLogic009','MapleLogic012','MapleLogic013'];
 const make=()=>new Map(ids.map(id=>[id,orig(id)]));
 const winds=s=>installWeeklyMotionControllers(s,read('weekly-andrius.lua'),read('weekly-dvalin.lua'));
 const before=make(),after=make();
 before.set(ids[1],winds(before.get(ids[1])));installBossGeometryVisibility(before);
 installBossGeometryVisibility(after);after.set(ids[1],winds(after.get(ids[1])));
 assert.deepEqual(before,after);
}
fs.mkdirSync(out,{recursive:true});
fs.writeFileSync(path.join(out,'MapleLogic010.lua'),installRaiden(controller));
fs.writeFileSync(path.join(out,'MapleLogic005.lua'),installWeeklyPoseTileBindings(installArt(orig('MapleLogic005'))));
fs.writeFileSync(path.join(out,'MapleView.lua'),installWeeklyPoseTileView(orig('MapleView')));
