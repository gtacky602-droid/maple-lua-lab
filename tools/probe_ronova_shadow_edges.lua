return function(C,xp,slot,dx,dy)
 local s=C.new(12);C.action(s,'story_start');C.grantExp(s,xp,'quest')
 C.enterStoryNode(s,'snezhnaya-hub');C.action(s,'story_accept:stygian-ronova-commission')
 C.enterStoryNode(s,'sne-stygian-last-gate');C.action(s,'stygian_start:ronova:extreme:troupe')
 local r=s.endgameRun;r.stage,r.phase,r.rest,r.protected=4,'ready',0,0
 C.step(s,1/60,{})
 local c=r.cast
 while c.t<251 do C.step(s,1/60,{}) end
 local p=c.shadows[slot];assert(p and not p.taken)
 local a=s.actors[s.active]
 a.x,a.y,a.ground,a.vy=p.x+dx,p.y+dy,false,-1300/60
 local life=r.life
 C.step(s,1/60,{})
 return {x=p.x,y=p.y,actorX=a.x,actorY=a.y,t=c.t,found=c.found,lifeGain=r.life-life,value=p.value,taken=p.taken==true}
end
