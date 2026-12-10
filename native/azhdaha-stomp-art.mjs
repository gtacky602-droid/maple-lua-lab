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
    ["j(b.lo+2,b.y-6,b.hi-b.lo-4,4,ah.now and'#ff885e'or'#fff0b6')",
     "j(b.lo+2,b.y-6,b.hi-b.lo-4,4,ah.now and'#ff885e'or'#fff0b6')\nif c.id=='WZ04' and ah.now then stompTip(j,b.lo,b.y,-1,c.element);stompTip(j,b.hi,b.y,1,c.element) end"],
    ["for _,aR in ipairs({-1,1})do j(x+aR*211*U/36-23,c.floor-48.4,46,48.4,n,.66)end",
     "for _,aR in ipairs({-1,1})do local center=x+aR*211*U/36;j(center-23,c.floor-48.4,46,48.4,n,.66);stompTip(j,center+aR*23,c.floor,aR,c.element) end"],
  ];
  for(const [anchor,value] of edits) {
    assert.equal(source.split(anchor).length,2,anchor);
    source=source.replace(anchor,()=>value);
  }
  return source;
}

