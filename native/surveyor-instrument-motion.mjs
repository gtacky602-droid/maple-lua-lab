import assert from 'node:assert/strict';

function replaceOne(source, before, after) {
  assert.equal(source.split(before).length, 2, 'Missing or repeated Surveyor anchor: '+before);
  return source.replace(before,after);
}

export function installSurveyorToolArt(source) {
  const old = 'function C.drawSurveyorArt(f,x,y,pose,d,c,flip)\nlocal k=C.surveyorArt[pose]\nj(f,k,x,y,k.profiles.legacy.height,d,c,flip)\nend';
  const replacement = [
    'function C.drawSurveyorArt(f,x,y,pose,d,c,flip,shape)',
    'local k=C.surveyorArt[pose]',
    'if shape then C.drawBossPose(f,k,x,y,k.profiles.legacy.height,d,c,shape,nil,3,flip)',
    'else j(f,k,x,y,k.profiles.legacy.height,d,c,flip) end',
    'end'
  ].join('\n');
  return replaceOne(source,old,replacement);
}

export function installSurveyorToolMotion(source, canonical) {
  const start=' local function surveyorToolPose(cast)';
  const end=' local function mechanismShape(slot,spec,now)';
  assert.equal(canonical.split(start).length,2);
  assert.equal(canonical.split(end).length,2);
  const parts=canonical.slice(canonical.indexOf(start),canonical.indexOf(end));
  const observe=' function surveyor.observe(frame,state,slot,spec,mode,profile)';
  let next=replaceOne(source,observe,parts+observe);
  const info='     info.zones[#info.zones+1]={left=area.left,right=area.right,top=area.top,bottom=area.bottom,active=live}';
  next=replaceOne(next,info, '     waterPulse(draws,cast.move.id,cast.tick,area)\n'+info);
  const call='  C.drawSurveyorArt({draws=draws},boss.x,boss.y,pose,mode,profile,boss.dir>0)';
  return replaceOne(next,call,call.slice(0,-1)+',surveyorToolPose(cast))');
}

