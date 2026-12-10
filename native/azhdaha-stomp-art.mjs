import assert from 'node:assert/strict';

export function installAzhdahaStompArt(source,canonical) {
  const start=' local function stompPose(c)',end=' local function strikePose(c)';
  for(const anchor of [start,end]) assert.equal(canonical.split(anchor).length,2);
  const helpers=canonical.slice(canonical.indexOf(start),canonical.indexOf(end));
  const edits=[
    [' local absorptionArt',helpers+' local absorptionArt'],
    ['local pose=e.hp>0 and absorptionPose(c)','local pose=e.hp>0 and (absorptionPose(c) or stompPose(c))'],
    ["C.drawBossPose(body,art,x,y,h,mode,profile,pose,nil,5,flip)",
     "C.drawBossPose(body,art,x,y,h,mode,profile,pose,nil,c.id=='WZ02' and 9 or 5,flip)"],
    ["else C.drawFieldDisplayArt(body,art,x,y,h,mode,profile,flip) end",
     "elseif c and c.id=='WZ04' and mode~='rect' then C.drawBossPose(body,castArt(art),x,y,h,mode,'legacy',function() return 0,0 end,nil,5,flip) else C.drawFieldDisplayArt(body,art,x,y,h,mode,profile,flip) end"],
    ["for _,aR in ipairs({-1,1})do j(x+aR*211*U/36-23,c.floor-48.4,46,48.4,n,.66)end",
     "for _,aR in ipairs({-1,1})do local center=x+aR*211*U/36;j(center-23,c.floor-48.4,46,48.4,n,.66) end;for _,aR in ipairs({-1,1})do local center=x+aR*211*U/36;stompTip(j,center+aR*23,c.floor,aR,c.element) end"],
  ];
  for(const [anchor,value] of edits) {
    assert.equal(source.split(anchor).length,2,anchor);
    source=source.replace(anchor,()=>value);
  }
  // The older packed-only infused-edge painter follows the body and the new active fronts.
  // Keep its existing tell, and let only the active shapes above paint during contact.
  const oldStart="  if c and c.variant=='WZ04.infused' then";
  const oldEnd="  if c and c.id=='WZ05' and w.form==3";
  for(const anchor of [oldStart,oldEnd]) assert.equal(source.split(anchor).length,2);
  const i=source.indexOf(oldStart), j=source.indexOf(oldEnd,i);
  assert(i>=0 && j>i);
  const old=source.slice(i,j);
  const loop="for _,ah in ipairs(aH(c,spec))do local b=ah.shape";
  assert.equal(old.split(loop).length,2);
  assert(old.endsWith("   end\n  end\n"));
  const tell=old.replace(loop,loop+"\n    if not ah.now then").replace(/   end\n  end\n$/,"    end\n   end\n  end\n");
  const active="  if c and c.id=='WZ04' then\n   for _,cue in ipairs(aH(c,spec)) do\n    if cue.now then local b=cue.shape;stompTip(j,b.lo,b.y,-1,c.element);stompTip(j,b.hi,b.y,1,c.element) end\n   end\n  end\n";
  return source.slice(0,i)+tell+active+source.slice(j);
}

