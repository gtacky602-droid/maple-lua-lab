-- Motion for ordinary field encounters. Shapes use the existing contact timer.
return function(C)
 local ease=C.stygianEase
 local enemyStyles={
  hilichurl='club',['ruin-guard']='guard',
  nobushi='sword',['treasure-scout']='scout',['armored-crab']='shell',['sternshield-crab']='shell',
  ['frostarm-lawachurl']='slam',['hunter-seeker']='machine',['dendro-fungus']='cap',
  ['grounded-geoshroom']='cap',['fanged-beast']='pounce',geovishap='pounce',
  ['fatui-skirmisher-cryogunner']='cannon',['fatui-skirmisher-pyroslinger']='rifle',
  ['tainted-water-spouting-phantasm']='surge',['tainted-water-splitting-phantasm']='surge',
  ['sled-maintenance-cart']='cart',['snow-mantle-beetle']='beetle',['sail-shell-crawler']='crawler',
  ['pebble-courier']='courier',['frost-pioneer-commander']='commander',['fatui-frost-operative']='thrust',
  ['fatui-wind-operative']='sweep',['primordial-bathysmal-vishap']='vishap',
  ['oprichniki-fireblade-shock-trooper']='fireblade',
 }
 -- Side-view art has a clear front. Frontal sprites keep their original orientation.
 local baseFacing={
  hilichurl=1,['hydro-slime']=1,['pyro-slime']=1,['cryo-slime']=1,
  ['fatui-skirmisher-cryogunner']=-1,['fatui-skirmisher-pyroslinger']=-1,
  ['fanged-beast']=-1,geovishap=-1,['sled-maintenance-cart']=-1,['snow-mantle-beetle']=-1,
  ['sail-shell-crawler']=-1,['pebble-courier']=-1,['fatui-frost-operative']=-1,
  ['fatui-wind-operative']=-1,['primordial-bathysmal-vishap']=-1,
  ['oprichniki-fireblade-shock-trooper']=-1,
 }
 local lunges={sword=11,pounce=11,scout=11,cart=17,beetle=12,crawler=11,courier=13,
                thrust=13,sweep=11,vishap=17,fireblade=14}
 local slimeMotion={
  ['hydro-slime']={height=11,charge=.25,land=.21,stretch=.18},
  ['pyro-slime']={height=15,charge=.31,land=.23,stretch=.29},
  ['cryo-slime']={height=9,charge=.14,land=.13,stretch=.13},
  ['anemo-slime']={height=25,charge=.19,land=.16,stretch=.20},
 }
 local fieldPoses={
  sword=function(u,v,wind,swing,recover,dir)
   local top=(1-v)^1.5
   local edge=math.max(0,dir*(u-.5)*2)^1.4*(1-v)^.7
   return dir*((-14*wind+19*swing-4*recover)*top+(23*swing-11*wind)*edge),
          (8*wind+11*swing)*top+(23*wind+10*swing)*edge
  end,
  scout=function(u,v,wind,swing,recover,dir)
   local top=(1-v)^1.6
   local arm=math.max(0,dir*(u-.5)*2)*(1-v)
   return dir*((-11*wind+15*swing)*top+15*swing*arm),
          (14*wind+7*swing+3*recover)*top-15*swing*arm
  end,
  shell=function(u,v,wind,swing,recover,dir)
   local top=(1-v)^.7
   local edge=(u-.5)*2
   return (edge*(26*swing-13*wind+4*recover)+dir*(6*swing-3*wind))*top,
          (12*wind+4*recover-9*swing*math.abs(edge))*top
  end,
  slam=function(u,v,wind,swing,recover,dir)
   local top=(1-v)^1.4
   local arms=(2*math.abs(u-.5))*(1-v)^.65
   return dir*(20*swing-6*wind)*top+(u-.5)*(19*wind+24*swing)*arms,
          (8*wind+26*swing+12*recover)*top-(27*wind-12*swing)*arms
  end,
  machine=function(u,v,wind,swing,_,dir)
   local side=(u-.5)*2
   local wings=math.abs(side)^1.5*(1-v)^.4
   return dir*(4-9*v)*swing+side*(14*swing-13*wind)*wings,
          (-19*wind+14*swing)*wings+dir*side*(7*wind+9*swing)
  end,
  cap=function(u,v,wind,swing,recover,dir)
   local top=(1-v)^1.8
   return (u-.5)*2*(8*wind-7*swing)*top+dir*(6*swing-2*wind)*top,
          (9*wind-14*swing+4*recover)*top+dir*(u-.5)*6*swing*top
  end,
  pounce=function(u,v,wind,swing,recover,dir)
   local front=(.5+dir*(u-.5))^1.65
   local top=(1-v)^.85
   return dir*((-11*wind+26*swing)*front+5*swing)*top,
          (12*wind-(8+15*front)*swing+7*recover)*top
  end,
  cannon=function(u,v,wind,swing,recover,dir)
   local top=(1-v)^1.3
   local brace=(.5+dir*(u-.5))*(1-v)
   return dir*((-3*wind-12*swing-3*recover)*top+12*wind*brace),
          5*wind*top-(8*wind+13*swing)*brace
  end,
  rifle=function(u,v,wind,swing,recover,dir)
   local top=(1-v)^1.8
   local arms=math.max(0,dir*(u-.5)*2)*(1-v)^.65
   return dir*((-15*swing-4*recover)*top+9*wind*arms),
          (-12*wind-18*swing+5*recover)*arms+4*wind*top
  end,
  surge=function(u,v,wind,swing,recover,dir)
   local upper=(1-v)^1.1
   return dir*(20*swing-10*wind-3*recover)*upper+(u-.5)*(-22*wind+24*swing)*upper,
          (12*wind+9*swing)*upper-11*dir*(u-.5)*swing*upper
  end
 }
 fieldPoses.cart=function(u,v,wind,swing,recover,dir)
  local cabin=(1-v)^1.5
  return dir*(-8*wind+17*swing-6*recover)*cabin,
         dir*(u-.5)*(13*wind-18*swing+7*recover)+(6*wind+3*recover)*cabin
 end
 fieldPoses.beetle=function(u,v,wind,swing,recover,dir)
  local shell=(1-v)^.9
  local horns=math.max(0,dir*(u-.5)*2)*(1-v)^.6
  return dir*(-4*wind+12*swing)*shell+dir*(17*swing-6*wind)*horns,
         (11*wind+6*recover)*shell-(10*swing-6*wind)*horns
 end
 fieldPoses.crawler=function(u,v,wind,swing,recover,dir)
  local sail=(1-v)^2
  local feet=math.max(0,(v-.5)*2)
  local front=(.5+dir*(u-.5))
  return dir*((-13*wind+16*swing)*sail+(9*swing-6*wind)*feet*(front-.5)),
         (8*wind-7*swing)*sail+feet*math.abs(u-.5)*(10*swing-4*recover)
 end
 fieldPoses.courier=function(u,v,wind,swing,recover,dir)
  local core=(1-v)^1.2
  return dir*(-9*wind+20*swing-4*recover)*core+(u-.5)*(6*wind-8*swing)*(1-v),
         (9*wind-9*swing+9*recover)*core
 end
 fieldPoses.commander=function(u,v,wind,swing,recover,dir)
  local shell=(u-.5)*2
  return shell*(-13*wind+25*swing+4*recover)+dir*(8*swing-7*wind)*(1-v),
         (v-.5)*(12*wind-14*swing)+shell*dir*(-7*wind+12*swing-6*recover)
 end
 fieldPoses.thrust=function(u,v,wind,swing,recover,dir)
  local body=(1-v)^1.6
  local weapon=math.max(0,dir*(u-.5)*2)*math.sin(math.pi*v*.9)
  return dir*((-13*wind+16*swing-5*recover)*body+(-13*wind+30*swing)*weapon),
         (8*wind+10*swing)*body-(12*wind+17*swing)*weapon
 end
 fieldPoses.sweep=function(u,v,wind,swing,recover,dir)
  local body=(1-v)^1.3
  local cape=math.max(0,-dir*(u-.5)*2)*(1-v)^.6
  return dir*((-15*wind+23*swing)*body-(23*swing+10*recover)*cape),
         (11*wind+17*swing)*body-22*wind*cape-13*recover*cape
 end
 fieldPoses.vishap=function(u,v,wind,swing,recover,dir)
  local fore=(.5+dir*(u-.5))^1.4
  local back=1-fore
  local shoulders=(1-v)^.8
  return dir*((-10*wind+31*swing)*fore-(14*wind+5*recover)*back)*shoulders,
         (17*wind-(8+13*fore)*swing+9*recover)*shoulders-7*wind*back
 end
 fieldPoses.fireblade=function(u,v,wind,swing,recover,dir)
  local shoulder=(1-v)^1.6
  local blade=math.max(0,dir*(u-.5)*2)*(1-v*.65)
  return dir*((-14*wind+21*swing)*shoulder+(-10*wind+22*swing)*blade),
         (10*swing+8*recover)*shoulder-27*wind*blade+13*swing*blade
 end
 fieldPoses.club=function(u,v,wind,swing,recover,dir)
  local top=(1-v)^1.4
  local arm=math.max(0,dir*(u-.5)*2)*(1-v)^.8
  return dir*((-9*wind+17*swing)*top+(8*wind+16*swing)*arm),
         (wind*8+swing*12+recover*3)*top+(7*swing-13*wind)*arm
 end
 fieldPoses.guard=function(u,v,wind,swing,recover,dir)
  local top=(1-v)^1.4
  local shoulder=(2*math.abs(u-.5))^1.45*top
  return dir*(-7*wind+14*swing)*top+(u-.5)*(11*wind+17*swing)*shoulder,
         (-13*wind+10*swing+7*recover)*shoulder
 end

 function C.hasOrdinaryEnemyMotion(art)
  return enemyStyles[art]~=nil or slimeMotion[art]~=nil
 end

 local function drawSlime(f,art,x,y,h,mode,profile,flip,pose,wind,age,dir)
  local bounce=age and age<.25 and math.sin(math.pi*(age+.035)/.285) or 0
  local landing=age and age>=.25 and age<.4 and 1-ease((age-.25)/.15) or 0
  local squash=wind*pose.charge+landing*pose.land
  local width=h*art.box[3]/art.box[4]*(1+squash*.63-.13*bounce)
  C.drawFieldDisplayArt(f,art,x+dir*7*bounce,y-pose.height*bounce,h*(1-squash+pose.stretch*bounce),
                       mode,profile,flip,nil,nil,nil,width)
 end

 function C.drawOrdinaryEnemyMotion(f,s,e,art,layout,mode,profile)
  local dir=e.contactFacing
  if not dir then return false end
  local slime,style=slimeMotion[e.art],enemyStyles[e.art]
  if not slime and not style then return false end
  local x,y,h=e.x-s.camera,e.y-layout.hover,layout.height
  local age=e.contactMotionAge
  local winding=e.warning>0
  local wind=winding and ease(1-e.warning/.65) or 0
  local swing=age and 1-ease(age/.25) or 0
  local recover=age and math.sin(math.pi*age/.5)*(1-swing) or 0
  local front=baseFacing[e.art]
  local flip=front~=nil and dir~=front
  if not winding and not age then
   C.drawFieldDisplayArt(f,art,x,y,h,mode,profile,flip)
  elseif slime then
   drawSlime(f,art,x,y,h,mode,profile,flip,slime,wind,age,dir)
  else
   local shape=fieldPoses[style]
   local aim=flip and -dir or dir
   local rise=(style=='machine' or style=='cap' or style=='surge') and (3*wind+5*swing) or 0
   local shift=(lunges[style] or 0)*dir*(swing-.36*wind)
   -- Keep the offsets proportional on the smaller enemies that share the same grid.
   local scale=math.min(1,h/85)
   local function pose(u,v)
    local dx,dy=shape(u,v,wind,swing,recover,aim)
    return dx*scale,dy*scale
   end
   C.drawBossPose(f,art,x+shift*scale,y-rise*scale,h,mode,profile,pose,nil,3,flip)
  end
  return true
 end
end
