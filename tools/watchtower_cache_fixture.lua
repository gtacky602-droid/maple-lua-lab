return function(ctx,recipe)
 local C=ctx.C
 local s=C.restore(recipe.checkpoint,12)
 C.enterStoryNode(s,recipe.atNode)
 local e
 for _,enemy in ipairs(s.enemies) do if enemy.spawnId=='mond-watchtower-1' then e=enemy end end
 assert(e and e.maxhp==45 and e.y==480)
 local a=s.actors[s.active]
 local art=C.watchtowerSheetArt
 local variants={idleFresh={'idle',45,0,1.9},idleWorn={'idle',12,0,1.9},
  brace={'brace',45,.5,0},raise={'raise',12,.5,0},swingFresh={'swing',33,0,3.14},
  swingWorn={'swing',12,0,3.14},staggerFresh={'stagger',33,0,2.82},staggerWorn={'stagger',12,0,2.82}}
 local poseArt={}
 for k,row in pairs(variants) do poseArt[k]=art[row[1]] end
 local x=e.x
 local function setup(pose,dir,shift)
  local v=variants[pose]
  e.x,e.hp,e.warning,e.cd=x+shift,v[2],v[3],v[4]
  a.x,a.y=e.x+dir*125,480;s.camera=x-480
 end
 -- The combined cache oracle also checks the body/shield ordering and the contact shape.
 local function verify(frame,mode,pose)
  local row=variants[pose];local chosen=art[e.hp<=18 and 'scuffed' or 'shield']
  local old=C.drawFieldDisplayArt
  local sequence={}
  C.drawFieldDisplayArt=function(f,asset,...)
   sequence[#sequence+1]=asset
   return old(f,asset,...)
  end
  local isolated={draws={}}
  C.nativeQuarryBody=mode;C.drawEnemyIdleArt(isolated,s,e,'sprite','h64c32');C.nativeQuarryBody=nil
  C.drawFieldDisplayArt=old
  local n=#chosen.profiles.h48c32.runs
  local expected=mode and n+1 or n+#poseArt[pose].profiles.h48c32.runs
  assert(#isolated.draws==expected)
  if mode then
   assert(sequence[1]==chosen and #sequence==1)
   local marker=isolated.draws[row[1]=='swing' and n+1 or 1]
   assert(marker.kind=='quarry_body' and marker.y+marker.h==e.y)
  else
   assert(#sequence==2 and sequence[row[1]=='swing' and 1 or 2]==chosen)
  end
  return n
 end
 return s,e,poseArt,setup,{'idleFresh','idleWorn','brace','raise','swingFresh','swingWorn','staggerFresh','staggerWorn'},verify
end
