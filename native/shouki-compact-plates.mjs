import assert from 'node:assert/strict';

export function installShoukiCompactPlates(source,helper){
 const marker=' local function drawGiantArms(frame,s,w,c,spec,profile,shapeFor,suppressed)';
 const call="C.drawSocketArt(frame,parts[sideName..name],x,y,math.max(.01,width*presence),1,-angle,'rect',profile)";
 for(const line of [marker,call])assert.equal(source.split(line).length,2,'Expected one '+line);
 assert(!source.includes('local compactArmAngles='));
 return source.replace(marker,()=>helper.trimEnd()+'\n'+marker).replace(call,'drawCompactGiantPlate(frame,parts[sideName..name],x,y,width*presence,angle,both)');
}
