import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

function once(source, anchor, replacement) {
  assert.equal(source.split(anchor).length,2,'Rerir trial anchor must occur exactly once');
  return source.replace(anchor,()=>replacement);
}

export function installRerirTrialBurst(source) {
  const web=readFileSync(new URL('../stygian-rerir-view.lua',import.meta.url),'utf8');
  const helper=web.match(/local function finalTrialOutline\(rect,c,entry,progress\)[\s\S]*?(?=local function shots\()/g);
  assert.equal(helper?.length,1);
  const renderer='return function(f,s,l,U,aw,ab)\nlocal b,c,v=l.boss,l.cast,f.endgameRun';
  source=once(source,renderer,helper[0]+renderer);
  source=once(source,'if f~=c then f.protected=q end','f.protected=q;f.burstDamage={}');
  source=once(source,"M.log(l,g,c,'protected',a.id,1,w.index)","f.burstDamage[a.id]=0\nM.log(l,g,c,'protected',a.id,1,w.index)");
  source=once(source,"M.log(l,g,c,'collapse',a.id,n,w.index)","f.burstDamage[a.id]=n\nM.log(l,g,c,'collapse',a.id,n,w.index)");
  source=once(source,'if not c.pickupsByMember then v.protected=c.burst.complete end',[
    'if e.burstDamage then',
    'v.trialResult={protected=e.protected,damage=e.burstDamage[s.actors[s.active].id] or 0}',
    "if c.t<1020 then v.hint=e.protected and '光が三つそろい、衝撃を防いだ' or string.format('全域衝撃　%dダメージ',v.trialResult.damage) end",
    'end'
  ].join('\n'));
  const stripes=[
    'if m.final then','for i=0,5 do','local ap=30+i*24',
    'd(ap,32,6,434,j,m.active and .83 or .42,true)',
    'd(960-ap-6,32,6,434,j,m.active and .83 or .42,true)','end','else'
  ].join('\n');
  source=once(source,stripes,'local visible=true\nif m.final then\nvisible=finalTrialOutline(d,c,m,e)\nelse');
  const report='v.areas[#v.areas+1]={left=z.left,right=z.right,top=z.top,bottom=z.bottom,index=m.index,active=m.active,final=m.final}';
  return once(source,report,'if visible then '+report+' end');
}
