import assert from 'node:assert/strict';
import {installChapterSheetProfiles} from './chapter-sheet-profiles.mjs';

function replaceOnce(source,anchor,value){
 assert.equal(source.split(anchor).length,2,'Expected exactly one '+anchor);
 return source.replace(anchor,()=>value);
}
export function installShoukiArmProfiles(source,art){
 assert(!source.includes('ctx.shoukiGiantArmSheetArt'));
 return installChapterSheetProfiles(source,art,'shoukiGiantArmSheetArt',-43100);
}
export function installShoukiArmReference(source){
 const anchor='refs[1].watchtowerSheetArt=assert(ctx.watchtowerSheetArt)';
 assert(!source.includes('refs[1].shoukiGiantArmSheetArt'));
 return replaceOnce(source,anchor,anchor+'\nrefs[1].shoukiGiantArmSheetArt=assert(ctx.shoukiGiantArmSheetArt)');
}
export function installShoukiArmController(source,canonical){
 const start=' local function drawGiantArms(',end=' function controller.observe(f,s,w,spec,mode,profile)';
 assert.equal(canonical.split(start).length,2);
 assert.equal(canonical.split(end).length,2);
 const code=canonical.slice(canonical.indexOf(start),canonical.indexOf(end));
 const observe='function E.observe(f,s,w,spec,bG,bd)';
 assert(!source.includes(start));
 assert(source.includes('local function U(w,i)\nreturn w.clock<'));
 assert(source.includes('local function am(spec,c,i)'));
 const ease='local function ease(t) local u=math.max(0,math.min(1,t));return u*u*(3-2*u) end\n';
 source=replaceOnce(source,observe,ease+code+observe);
 const anchor='C.drawFieldDisplayArt(S,C.shoukiWeeklyArt[bB],e.x-s.camera,bs,height,bG,bd,false)';
 // Clip the posed torso first: rotated arm rectangles need their rotated corners.
 const tail='table.move(f.draws,1,#f.draws,#S.draws+1,S.draws)\nf.draws=S.draws';
 assert.equal(source.split(anchor).length,2);
 return replaceOnce(source,tail,'if bB==\'upper\' then b.giantArms=drawGiantArms(S,s,w,c,spec,bd,am,U) end\n'+tail);
}
