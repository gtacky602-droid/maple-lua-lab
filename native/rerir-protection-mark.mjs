import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

function once(s,anchor,replacement){
  assert.equal(s.split(anchor).length,2,'unexpected R502 source around '+anchor);
  return s.replace(anchor,()=>replacement);
}

export function installRerirMark(boss,view){
  const web=readFileSync(new URL('../stygian-rerir-view.lua',import.meta.url),'utf8');
  const helper=web.slice(web.indexOf(' local markOffsets='),web.indexOf(' local function pickups('));
  assert.ok(helper.startsWith(' local markOffsets=') && helper.includes('f.endgameRun.protectionMark'));
  const helpers=once(helper,'if free then places','if free and C.rerirHUDAllows(l,t) then places');
  const renderer='return function(f,s,l,U,aw,ab)\nlocal b,c,v=l.boss,l.cast,f.endgameRun';
  boss=once(boss,renderer,helpers+renderer);
  const tail='T(d,A.rays,c.shots,U.arena.floor)\nend\nf.commands=#f.draws';
  boss=once(boss,tail,`T(d,A.rays,c.shots,U.arena.floor)
if e and e.collected==3 and c.t>=120 and c.t<1020 and l.status=='fighting' and s.actors[s.active].hp>0 then
 protectionMark(f,s,s.actors[s.active],c)
end
end
f.commands=#f.draws`);
  const anchor='local cw,ch,paintClock=1600,900,0';
  view=once(view,anchor,anchor+`
function C.rerirHUDAllows(x,y)
 local left,right=(x-2)*cw/960,(x+34)*cw/960
 local top,bottom=(y-2)*ch/540,(y+34)*ch/540
 -- Reserve anchored mini-map, journal/effects, HP/EXP and shortcut panels.
 if (left<222 and top<151) or (right>cw-324 and top<165) then return false end
 if top>ch-8 or (bottom>ch-108 and (left<565 or right>cw-298)) then return false end
 -- Fixed center anchors of Info, Notice and Timing, expressed in canvas units.
 local function hits(w,up,h)
  return left<cw/2+w/2 and right>cw/2-w/2 and top<ch/2-up+h/2 and bottom>ch/2-up-h/2
 end
 return not(hits(780,250,50) or hits(1160,207,50) or hits(700,150,40))
end`);
  return {MapleLogic013:boss,MapleView:view};
}

