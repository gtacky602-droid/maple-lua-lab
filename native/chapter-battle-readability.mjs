import assert from 'node:assert/strict';
import { installChapterSheetProfiles } from './chapter-sheet-profiles.mjs';

function replaceOnce(source, anchor, text) {
  assert.equal(source.split(anchor).length, 2, 'Expected one Lua anchor: '+anchor);
  return source.replace(anchor, () => text);
}

function section(source, start, end) {
  const first=source.indexOf(start), last=source.indexOf(end, first);
  assert(first>=0 && last>first, 'Expected ordered Lua boundaries: '+start+', '+end);
  return source.slice(first,last);
}

export function updateLanternSheetLighting(source, art) {
  const existing=section(source,'local lanternSheetArt={}','ctx.lanternSheetArt=lanternSheetArt');
  const before=replaceOnce(source,existing+'ctx.lanternSheetArt=lanternSheetArt\n','');
  return installChapterSheetProfiles(before,art,'lanternSheetArt',-42018);
}

export function installAmberArrowCue(source, canonical) {
  const pulse='local function bO(s,g)';
  const helpers=section(canonical,'local chapterCueNodes=','local function pulse');
  source=replaceOnce(source,pulse,helpers+pulse);
  const ring="elseif not(F or stakeLightning)and(g.interval==.3 or g.travelSpeed or g.element=='electro')then";
  source=replaceOnce(source,ring,[
    "elseif amberUsesBow(s,g.id,g.key) then",
    " if g.key=='skill2' and selected[1] then",
    "  queueAmberArrow(s,g.x,g.y,g.dir,selected[1],g.color)",
    " end",
    ring,
  ].join('\n'));
  const cast="if key=='SK10'then";
  source=replaceOnce(source,cast,[
    "if amberUsesBow(s,a.id,key) then",
    " queueAmberArrow(s,a.x,a.y,a.dir,ts[1],color)",
    "elseif key=='SK10'then",
  ].join('\n'));
  const generic="elseif key~='SK12'and key~='SK07'and key~='SK15'then";
  source=replaceOnce(source,generic,"elseif key~='SK12'and key~='SK07'and key~='SK15'and not(key=='skill3' and amberChapterCue(s,a.id)) then");
  const placement='s.decoys=s.decoys or{};s.decoys[#s.decoys+1]={x=g.x,y=a.y,life=4,owner=a.id,id=-1,inv=0}';
  source=replaceOnce(source,placement,placement
    +"\nif amberChapterCue(s,a.id) then s.effects[#s.effects+1]={x=g.x,y=a.y-20,life=.16,amberDecoyCue=true,color=color} end");
  const draw='local function aA(aQ,e,ag)';
  const arrow=section(canonical,'local function drawAmberArrow','local function drawSeedTrail');
  source=replaceOnce(source,draw,arrow+draw);
  const kind='elseif e.seedTrail then aA(aQ,e,s.camera)';
  return replaceOnce(source,kind,'elseif e.amberDecoyCue then drawAmberDecoyCue(aQ,e,s.camera)\nelseif e.amberArrow then drawAmberArrow(aQ,e,s.camera)\n'+kind);
}

export function outlineBattleText(uiSection, controlIds, wire) {
  const {fields,one,field,replace}=wire;
  const ids=new Set(controlIds.map(BigInt));
  assert.equal(ids.size,2);
  const seen=new Set();
  const mapped=fields(uiSection).map(record=>{
    if(record.id!==502 || record.wire!==2) return record.raw;
    const id=one(record.data,501,0);
    if(!ids.has(id)) return record.raw;
    assert(!seen.has(id));
    seen.add(id);
    const blocks=fields(record.data);
    const textBlock=blocks.filter(row=>row.id===505 && row.wire===2 && one(row.data,502,0)===84n);
    assert.equal(textBlock.length,1,'Expected one text component for the caption');
    const block=textBlock[0], inner=one(block.data,503), text=one(inner,75);
    assert(one(text,506,0)===1n,'Expected explicitly disabled outline');
    const outlined=replace(Buffer.concat(fields(text).filter(row=>row.id!==506).map(row=>row.raw)),507,0,0xff151825);
    const patched=field(505,2,replace(block.data,503,2,replace(inner,75,2,outlined)));
    return field(502,2,Buffer.concat(blocks.map(row=>row===block?patched:row.raw)));
  });
  assert.deepEqual(seen,ids);
  return Buffer.concat(mapped);
}
