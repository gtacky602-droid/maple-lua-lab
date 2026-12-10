return function(C,data,shell,core,farka,poses,pyro,electroShell,electroCore,geo)
 local indexedAssets=setmetatable({},{__mode='k'})
 local batchIds=setmetatable({},{__mode='k'})
 local nextBatchId=0
 function C.rectBatchIds(batches)
  local ids={}
  for i,runs in ipairs(batches) do ids[i]=batchIds[runs] or false end
  return ids
 end
 local function indexedRuns(asset)
  local cached=indexedAssets[asset]
  if cached then return cached end
  local runs,palette,indices={},{},{}
  for i,r in ipairs(asset.runs) do
   local color=r[5]
   local index=indices[color]
   if not index then index=#palette+1;palette[index]=color;indices[color]=index end
   runs[i]={r[1],r[2],r[3],r[4],index}
  end
  cached={runs=runs,palette=palette}
  indexedAssets[asset]=cached
  return cached
 end
 local function rectBatch(f,asset)
  local index=f.rectIndex[asset]
  if not index then
   index=#f.rectBatches+1
   f.rectBatches[index],f.rectIndex[asset]=asset.runs,index
   -- Asset run tables are immutable. Per-frame clipped runs have no reusable ID.
   if not batchIds[asset.runs] then
    nextBatchId=nextBatchId+1
    batchIds[asset.runs]=nextBatchId
   end
  end
  return index
 end
 local function bodyRow(row,height,band)
  if not band then return row end
  local cut=height*.28
  if row<=cut then return row*(band/.28) end
  return height*band+(row-cut)*((1-band)/.72)
 end
 local function draw(f,assetData,x,y,h,mode,profile,flip,palette,tint,opacity,band,width)
  local w=width or h*assetData.box[3]/assetData.box[4];local anchor=assetData.anchorX or .5;local left=x-(flip and (1-anchor) or anchor)*w
  if mode=='rect' then
   local asset=assetData.profiles[profile] or assetData.profiles.legacy
   if f.rectIndex and not f.clipToViewport then
    local batchAsset,colors=asset,nil
    if palette then
     batchAsset=indexedRuns(asset)
     colors={}
     for i,color in ipairs(batchAsset.palette) do colors[i]=palette[color] or color end
    end
    f.draws[#f.draws+1]={kind='rect_runs',batch=rectBatch(f,batchAsset),x=left,y=y-h,w=w,h=h,
     gridWidth=asset.width,gridHeight=asset.height,flip=not not flip,opacity=opacity,bodyBand=band,palette=colors}
    return
   end
   local clipped=f.rectBatches and f.clipToViewport and not palette and {} or nil
   local indexed=clipped and indexedRuns(asset)
   for i,r in ipairs(asset.runs) do
    local rx=left+(flip and (asset.width-r[1]-r[3]) or r[1])*w/asset.width
    local row=bodyRow(r[2],asset.height,band)
    local height=band and bodyRow(r[2]+r[4],asset.height,band)-row or r[4]
    local ry=y-h+row*h/asset.height
    local rw,rh=r[3]*w/asset.width+.05,height*h/asset.height+.05
    -- Keep a one-pixel margin for fractional rectangle edges on the 960 x 540 stage.
    if not f.clipToViewport or (rx<961 and rx+rw>-1 and ry<541 and ry+rh>-1) then
     if clipped then clipped[#clipped+1]=indexed.runs[i]
     else f.draws[#f.draws+1]={kind='rect',x=rx,y=ry,w=rw,h=rh,color=palette and palette[r[5]] or r[5],opacity=opacity} end
    end
   end
   if clipped and #clipped>0 then
    local index=#f.rectBatches+1
    f.rectBatches[index]=clipped
    f.draws[#f.draws+1]={kind='rect_runs',batch=index,x=left,y=y-h,w=w,h=h,
     gridWidth=asset.width,gridHeight=asset.height,flip=not not flip,opacity=opacity,palette=indexed.palette,bodyBand=band}
   end
  else f.draws[#f.draws+1]={kind='boss_sprite',source=assetData.source,anchorX=anchor,flip=not not flip,x=x,y=y,w=w,h=h,box=assetData.box,tint=tint,opacity=opacity,bodyBand=band} end
 end
 function C.drawSocketArt(f,art,x,y,w,dir,angle,mode,profile,opacity)
  local h=w*art.box[4]/art.box[3]
  local ax,ay=art.anchorX or .5,art.anchorY or .5
  local theta=-dir*angle
  if mode~='rect' then
   f.draws[#f.draws+1]={kind='boss_sprite',source=art.source,anchorX=ax,anchorY=ay,rotation=theta,
    x=x,y=y,w=w,h=h,box=art.box,flip=dir<0,opacity=opacity}
   return
  end
  local co,si=math.cos(theta),math.sin(theta)
  local runs=art.profiles[profile] or art.profiles.legacy
  if f.rectIndex and not f.clipToViewport then
   f.draws[#f.draws+1]={kind='rect_runs',batch=rectBatch(f,runs),x=x,y=y,w=w,h=h,
    gridWidth=runs.width,gridHeight=runs.height,flip=dir<0,opacity=opacity,
    anchorX=ax,anchorY=ay,rotation=theta,rotationCos=co,rotationSin=si}
   return
  end
  local sx,sy=w/runs.width,h/runs.height
  for _,r in ipairs(runs.runs) do
   local left=-w*ax+r[1]*sx
   if dir<0 then left=-left-r[3]*sx end
   local top=-h*ay+r[2]*sy
   f.draws[#f.draws+1]={kind='rect',x=x+co*left-si*top,y=y+si*left+co*top,
    w=r[3]*sx+.05,h=r[4]*sy+.05,color=r[5],rotation=theta,opacity=opacity}
  end
 end
 function C.drawRegisvineArt(f,b,mode,profile) draw(f,data,b.x,480,b.phase=='down' and 100 or 200,mode,profile) end
 function C.drawSnowSweeperArt(f,x,y,pose,height,mode,profile,flip)
  draw(f,C.snowSweeperArt[pose],x,y,height,mode,profile,flip)
 end
 function C.drawFrostAntlerArt(f,x,y,pose,height,mode,profile,flip)
  draw(f,C.frostAntlerArt[pose],x,y,height,mode,profile,flip)
 end
 function C.drawWindwardTowerArt(f,x,y,pose,height,mode,profile,flip)
  draw(f,C.windwardTowerArt[pose],x,y,height,mode,profile,flip)
 end
 function C.drawRubbleSifterArt(f,x,y,pose,height,mode,profile,flip)
  draw(f,C.rubbleSifterArt[pose],x,y,height,mode,profile,flip)
 end
 function C.drawPrismWalkerArt(f,x,y,height,mode,profile,flip)
  draw(f,C.prismWalkerArt.idle,x,y,height,mode,profile,flip)
 end
 function C.drawIceCrawlerArt(f,x,y,pose,height,mode,profile,flip)
  draw(f,C.iceCrawlerArt[pose],x,y,height,mode,profile,flip)
 end
 function C.drawRimeHareArt(f,x,y,height,mode,profile,flip)
  draw(f,C.rimeHareArt.idle,x,y,height,mode,profile,flip)
 end
 function C.drawTeaBoulderArt(f,x,y,height,mode,profile,flip)
  draw(f,C.teaBoulderArt.idle,x,y,height,mode,profile,flip)
 end
 function C.drawPlateTailArt(f,x,y,height,mode,profile,flip)
  draw(f,C.plateTailArt.idle,x,y,height,mode,profile,flip)
 end
 function C.drawFieldDisplayArt(f,art,x,y,height,mode,profile,flip,palette,tint,opacity,width)
  draw(f,art,x,y,height,mode,profile,flip,palette,tint,opacity,nil,width)
 end
 -- Facing is the direction the unmirrored artwork points toward.
 local swimStyles={
  ['hunters-ray']={facing=-1,reach=24,turn=.91,stroke=5.4,wide=.035,tall=.075,bob=3},
  blubberbeast={facing=-1,reach=17,turn=.69,stroke=4.1,wide=.045,tall=.055,bob=4},
  ['cherubic-sea-hare']={facing=1,reach=19,turn=1.13,stroke=7.1,wide=.04,tall=.07,bob=3},
  ['hat-jellyfish-blue']={reach=6,turn=.58,stroke=4.3,wide=.065,tall=.085,bob=7},
  ['hat-jellyfish-gold']={reach=7,turn=.72,stroke=5.1,wide=.075,tall=.09,bob=6},
 }
 function C.drawWildlifeArt(f,s,animal,mode,profile)
  local layout,art=C.enemyArtLayout[animal.art],C.enemyIdleArt[animal.art]
  local x,y,h=animal.x-s.camera,animal.y,layout.height
  local width=h*art.box[3]/art.box[4]
  local flip=animal.flip
  local style=swimStyles[animal.art]
  if style then
   local elapsed=s.t-(s.storyEnteredAt or s.t)
   local angle=elapsed*style.turn
   local stroke=math.sin(elapsed*style.stroke)
   local direction=(style.facing or 1)*(flip and -1 or 1)
   x=x+direction*style.reach*math.sin(angle)
   y=y+style.bob*math.sin(angle*1.6)
   h=h*(1-style.tall*stroke)
   local turn=0
   if style.facing then
    local heading=math.cos(angle)
    if heading<0 then flip=not flip end
    turn=.38*(1-math.abs(heading))
   end
   width=width*(1+style.wide*stroke-turn)
  else
   y=y+3*math.sin(s.t*1.4)
  end
  local anchor=art.anchorX or .5
  local left=x-width*(flip and (1-anchor) or anchor)
  if left<960 and left+width>0 then
   draw(f,art,x,y,h,mode,profile,flip,nil,nil,nil,nil,width)
  end
 end
 local poseGrids=setmetatable({},{__mode='k'})
 local function poseCells(art,profile,columns,band)
  local grids=poseGrids[art] or {};poseGrids[art]=grids
  local key=profile..':'..columns..(band and ':human' or '')
  if grids[key] then return grids[key] end
  local grid=art.profiles[profile] or art.profiles.legacy
  local cells={}
  local bx,by,bw,bh=table.unpack(art.box)
  local function edge(part,size) return math.floor(part*size+.5) end
  local rows=band and {0,.125,.25,.28,.375,.5,.625,.75,.875,1} or {0,.125,.25,.375,.5,.625,.75,.875,1}
  for row=1,#rows-1 do
   local top,bottom=edge(rows[row],grid.height),edge(rows[row+1],grid.height)
   for column=0,columns-1 do
    local left,right=edge(column/columns,grid.width),edge((column+1)/columns,grid.width)
    local runs={}
    for _,run in ipairs(grid.runs) do
     local x1,y1=math.max(left,run[1]),math.max(top,run[2])
     local x2,y2=math.min(right,run[1]+run[3]),math.min(bottom,run[2]+run[4])
     if x2>x1 and y2>y1 then runs[#runs+1]={x1-left,y1-top,x2-x1,y2-y1,run[5]} end
    end
    if #runs>0 then
     local u,v,uEnd,vEnd=left/grid.width,top/grid.height,right/grid.width,bottom/grid.height
     local x1,y1=edge(u,bw),edge(v,bh)
     local x2,y2=edge(uEnd,bw),edge(vEnd,bh)
     local tile={source=art.source,box={bx+x1,by+y1,x2-x1,y2-y1},
                 profiles={[profile]={width=right-left,height=bottom-top,runs=runs}}}
     cells[#cells+1]={u=u,v=v,uEnd=uEnd,vEnd=vEnd,tile=tile}
    end
   end
  end
  grids[key]=cells
  return cells
 end
 function C.drawBossPose(f,art,x,y,h,mode,profile,pose,opacity,columns,flip,band)
  profile=profile or 'legacy'
  local width=h*art.box[3]/art.box[4]
  local left=x-(art.anchorX or .5)*width
  for _,cell in ipairs(poseCells(art,profile,columns or 1,band)) do
   local u,v=(cell.u+cell.uEnd)/2,(cell.v+cell.vEnd)/2
   local dx1=pose(cell.u,v)
   local dx2=pose(cell.uEnd,v)
   local _,dy1=pose(u,cell.v)
   local _,dy2=pose(u,cell.vEnd)
   local x1,x2=left+cell.u*width+dx1,left+cell.uEnd*width+dx2
   if flip then x1,x2=2*x-x2,2*x-x1 end
   local top=y-h*(1-bodyRow(cell.v,1,band))+dy1
   local bottom=y-h*(1-bodyRow(cell.vEnd,1,band))+dy2
   local visible=not f.clipToViewport or x1<961 and x2>-1 and top<541 and bottom>-1
   if visible and x2>x1 and bottom>top then
    draw(f,cell.tile,(x1+x2)/2,bottom,bottom-top,mode,profile,flip,nil,nil,opacity,nil,x2-x1)
   end
  end
 end
 function C.stygianEase(t)
  local u=math.max(0,math.min(1,t))
  return u*u*(3-2*u)
 end
 local ease=C.stygianEase
 function C.stygianBeat(t,windows,recovery)
  if not t then return 0,0,0,0 end
  local wind,hit,settle,index=0,0,0,0
  for i,w in ipairs(windows or {}) do
   local age=t-w[1]
   if age<0 then
    local tell=i==1 and math.max(1,math.min(60,w[1])) or 23
    wind=ease(1+age/tell)
    break
   end
   index=i
   hit=1-ease(age/14)
   settle=ease(age/8)*(1-ease((age-8)/25))
  end
  if recovery and t>=recovery then
   local age=t-recovery
   settle=math.max(settle,ease((age+3)/9)*(1-ease((age-6)/37)))
   wind=0
  end
  return wind,hit,settle,index
 end
 function C.stygianGrip(lean,dip,h,above)
  local proportion=math.max(0,above/h)
  return lean*math.min(1,proportion/.78),dip*math.min(1,proportion/.46)
 end
 function C.drawBracedBoss(f,art,x,y,h,mode,profile,lean,dip,opacity)
  if math.abs(lean)<.05 and math.abs(dip)<.05 then
   draw(f,art,x,y,h,mode,profile,false,nil,nil,opacity)
   return
  end
  C.drawBossPose(f,art,x,y,h,mode,profile,function(_,v)
   return C.stygianGrip(lean,dip,1,1-v)
  end,opacity)
 end
 function C.drawTallerHumanArt(f,art,x,y,height,mode,profile,flip,opacity,time,pose,columns)
  -- Move the shoulder boundary slightly, keeping overall height and foot position fixed.
  local band=.25+math.floor(4*math.sin((time or 0)*3)+.5)*.001
  if pose then
   C.drawBossPose(f,art,x,y,height,mode,profile,pose,opacity,columns,flip,band)
  else
   draw(f,art,x,y,height,mode,profile,flip,nil,nil,opacity,band)
  end
 end
 function C.drawPyroRegisvineArt(f,b,mode,profile) draw(f,pyro,b.x,480,b.phase=='down' and 100 or 200,mode,profile) end
 function C.drawFarkaArt(f,b,mode,profile)
  local index=({charge_warning=1,charge=2,sweep_warning=1,followup_warning=1,recover=4})[b.phase]
  if (b.slashUntil or 0)>0 then index=3 end
  local asset=index and poses[index] or farka;local h=index and asset.box[4]*110/poses[4].box[4] or 110
  draw(f,asset,b.x,480,h,mode,profile,(b.facing or -1)>0)
 end
 function C.drawAnemoPart(f,part,x,y,h,mode,profile) draw(f,part=='shell' and shell or core,x,y,h,mode,profile) end
 function C.drawElectroPart(f,part,x,y,h,mode,profile) draw(f,part=='shell' and electroShell or electroCore,x,y,h,mode,profile) end
 function C.drawOceanidPart(f,part,x,y,h,mode,profile,flip)
  if C.oceanidArt and C.oceanidArt[part] then draw(f,C.oceanidArt[part],x,y,h,mode,profile,flip);return true end
 end
 function C.drawPrimoArt(f,b,mode,profile) draw(f,C.primoArt,b.x,480,140,mode,profile,(b.facing or -1)>0) end
 function C.drawPrimoFieldArt(f,b,x,pose,height,mode,profile,palette)
  draw(f,C.primoFieldArt[pose],x,b.y,height,mode,profile,b.facing>0,palette,b.tint)
 end
 function C.drawMaguuArt(f,b,mode,profile)
  local stance=b.phase=='iai_warning' or b.phase=='sweep_warning' or b.phase=='combo_warning'
  local slash=(b.slashTime or 0)>0
  draw(f,slash and C.maguuSlashArt or stance and C.maguuStanceArt or C.maguuArt,b.x,480,slash and 140 or stance and 130 or 150,mode,profile,(b.facing or -1)>0)
 end
 function C.drawMaguuMask(f,x,y,h,facing,mode,profile) draw(f,C.maguuMaskArt,x,y,h,mode,profile,(facing or -1)>0) end
 function C.drawGeoPart(f,part,x,y,h,mode,profile) draw(f,geo[part],x,y,h,mode,profile) end
 function C.drawThunderArt(f,b,mode,profile) draw(f,C.thunderArt,b.x,465,150,mode,profile,false) end
 function C.drawCryoHypostasisFieldArt(f,x,y,pose,mode,profile)
  local art=C.cryoHypostasisFieldArt[pose]
  local bottom=y-(pose=='wheel' and 2 or 13)
  draw(f,art,x,bottom,art.profiles.legacy.height,mode,profile,false)
 end
 function C.drawPyroHypostasisFieldArt(f,x,y,pose,mode,profile,dir)
  local art=C.pyroHypostasisFieldArt[pose]
  local bottom=y-(pose=='boar' and 3 or 13)
  draw(f,art,x,bottom,art.profiles.legacy.height,mode,profile,(pose=='boar' or pose=='snake') and dir==1)
 end
 function C.drawHydroHypostasisFieldArt(f,x,y,pose,mode,profile,dir)
  local art=C.hydroHypostasisFieldArt[pose]
  draw(f,art,x,y-15,art.profiles.legacy.height,mode,profile,(pose=='dolphin' or pose=='ray') and dir==1)
 end
 local wolflordPoseOffsets={idle=36,ram=44,tail=-8,jaw=14,recover=34,skull=0}
 function C.drawWolflordFieldArt(f,x,y,pose,mode,profile,dir)
  local art=C.wolflordFieldArt[pose]
  draw(f,art,x,y-wolflordPoseOffsets[pose],art.profiles.legacy.height,mode,profile,dir>0)
 end
 local ruinSerpentPoseOffsets={idle=8,roll=11,dive=0,emerge=0,bombs=8,drill=0}
 function C.drawRuinSerpentFieldArt(f,x,y,pose,scale,mode,profile,flip)
  local art=C.ruinSerpentFieldArt[pose]
  draw(f,art,x,y-ruinSerpentPoseOffsets[pose]*scale,art.profiles.legacy.height*scale,mode,profile,flip)
 end
 function C.drawBathysmalFieldArt(f,x,y,index,pose,mode,profile,flip)
  local poses=index==1 and C.rimebiterFieldArt or C.bolteaterFieldArt
  if pose=='recover' then
   local art=poses.idle
   draw(f,art,x,y,94,mode,profile,flip,nil,nil,nil,nil,110*art.box[3]/art.box[4])
  else
   local art=poses[pose]
   draw(f,art,x,y,pose=='idle' and 110 or art.profiles.legacy.height,mode,profile,flip)
  end
 end
 function C.drawAeonblightFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.aeonblightFieldArt[pose]
  draw(f,art,x,y,pose=='idle' and 144 or art.profiles.legacy.height,mode,profile,flip)
 end
 local dendroOffsets={idle=14,vine=14,ball=8,core=13}
 function C.drawDendroHypostasisFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.dendroHypostasisFieldArt[pose]
  local h=pose=='idle' and 108 or art.profiles.legacy.height
  draw(f,art,x,y-dendroOffsets[pose],h,mode,profile,flip)
 end
 local asimonOffsets={idle=8,ray=5,pillars=5,cloak=3,recover=1}
 function C.drawAsimonFieldArt(f,x,y,pose,mode,profile,flip,opacity)
  local art=C.asimonFieldArt[pose]
  local h=pose=='idle' and 120 or art.profiles.legacy.height
  draw(f,art,x,y-asimonOffsets[pose],h,mode,profile,flip,nil,nil,opacity)
 end
 local wenutOffsets={idle=6,sweep=21,stream=0,dive=16,emerge=0,orb=0}
 function C.drawWenutFieldArt(f,x,y,pose,scale,mode,profile,flip)
  local art=C.wenutFieldArt[pose]
  draw(f,art,x,y-wenutOffsets[pose]*scale,art.profiles.legacy.height*scale,mode,profile,flip)
 end
 function C.drawBaptistFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.baptistFieldArt[pose]
  local height=pose=='idle' and 146 or art.profiles.legacy.height
  draw(f,art,x,y-22,height,mode,profile,flip)
 end
 function C.drawEmperorFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.emperorFieldArt[pose]
  draw(f,art,x,y,art.profiles.legacy.height,mode,profile,flip)
 end
 local seahorseOffsets={idle=12,sweep=7,charge=12,dive=8,dim=2}
 function C.drawSeahorseFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.seahorseFieldArt[pose]
  local height=pose=='idle' and 145 or art.profiles.legacy.height
  draw(f,art,x,y-seahorseOffsets[pose],height,mode,profile,flip)
 end
 function C.drawGeneratorFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.generatorFieldArt[pose]
  draw(f,art,x,y-10,pose=='idle' and 141 or art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawTulpaFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.tulpaFieldArt[pose]
  draw(f,art,x,y,pose=='idle' and 155 or art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawIcewindFieldArt(f,x,y,element,pose,mode,profile,flip)
  local anemo=element=='anemo'
  local art=(anemo and C.coppeliaFieldArt or C.coppeliusFieldArt)[pose]
  draw(f,art,x,y-(anemo and 9 or 0),art.profiles.legacy.height,mode,profile,flip==anemo)
 end
 function C.drawLegatusFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.legatusFieldArt[pose]
  draw(f,art,x,y,pose=='idle' and 155 or art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawSuanniFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.suanniFieldArt[pose]
  draw(f,art,x,y,pose=='idle' and 154 or art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawQucusaurFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.qucusaurFieldArt[pose]
  draw(f,art,x,y,pose=='idle' and 156 or art.profiles.legacy.height,mode,profile,flip~=(pose=='idle'))
 end
 function C.drawYumkaFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.yumkaFieldArt[pose]
  draw(f,art,x,y,pose=='idle' and 162 or art.profiles.legacy.height,mode,profile,flip~=(pose=='idle'))
 end
 function C.drawConfigDeviceFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.configDeviceFieldArt[pose]
  draw(f,art,x,y,pose=='idle' and 156 or art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawPapillaFieldArt(f,x,y,pose,height,mode,profile,flip)
  draw(f,C.papillaFieldArt[pose],x,y,height,mode,profile,flip)
 end
 function C.drawLavaDragonFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.lavaDragonFieldArt[pose]
  draw(f,art,x,y,art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawOverseerFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.overseerFieldArt[pose]
  draw(f,art,x,y,pose=='idle' and 172 or art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawKnuckleDuckFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.knuckleDuckFieldArt[pose]
  draw(f,art,x,y,art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawBattleshipFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.battleshipFieldArt[pose]
  draw(f,art,x,y,art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawFrostnightHerraFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.frostnightHerraFieldArt[pose]
  draw(f,art,x,y,art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawWhispererNightmaresFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.whispererNightmaresFieldArt[pose]
  draw(f,art,x,y,art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawMoonflyFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.moonflyFieldArt[pose]
  draw(f,art,x,y,art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawMoongeckoFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.moongeckoFieldArt[pose]
  draw(f,art,x,y,art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawSpiritspeakerFieldArt(f,x,y,pose,mode,profile,flip,opacity)
  local art=C.spiritspeakerFieldArt[pose]
  draw(f,art,x,y,art.profiles.legacy.height,mode,profile,flip,nil,nil,opacity)
 end
 function C.drawFallenVigilFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.fallenVigilFieldArt[pose]
  draw(f,art,x,y,art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawFlugelFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.flugelFieldArt[pose]
  draw(f,art,x,y,art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawDriftingSnowFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.driftingSnowFieldArt[pose]
  local offsets={idle=2,ready=2,slash=0,cast=0,coffin=11,down=0,spear=0}
  draw(f,art,x,y+offsets[pose],art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawImmortalConstructFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.immortalConstructFieldArt[pose]
  draw(f,art,x,y,art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawWavebinderFieldArt(f,x,y,pose,mode,profile,flip)
  local art=C.wavebinderFieldArt[pose]
  draw(f,art,x,y+(pose=='down' and 12 or 0),art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawLoomArt(f,x,y,pose,mode,profile,shape)
  local art=C.loomArt[pose]
  local h=art.profiles.legacy.height
  if shape then C.drawBossPose(f,art,x,y,h,mode,profile,shape,nil,3)
  else draw(f,art,x,y,h,mode,profile,false) end
 end
 function C.drawSurveyorArt(f,x,y,pose,mode,profile,flip,shape)
  local art=C.surveyorArt[pose]
  local h=art.profiles.legacy.height
  if shape then C.drawBossPose(f,art,x,y,h,mode,profile,shape,nil,3,flip)
  else draw(f,art,x,y,h,mode,profile,flip) end
 end
 function C.drawAndriusWeeklyArt(f,x,y,pose,height,mode,profile,flip,opacity,shape)
  local art=C.andriusWeeklyArt[pose]
  local size=art.profiles.legacy.height*(height/180)
  if shape then C.drawBossPose(f,art,x,y,size,mode,profile,shape,opacity,5,flip)
  else draw(f,art,x,y,size,mode,profile,flip,nil,nil,opacity) end
 end
 function C.drawDvalinWeeklyArt(f,x,y,pose,height,mode,profile,flip)
  draw(f,C.dvalinWeeklyArt[pose],x,y,height,mode,profile,flip)
 end
 function C.drawThunderFieldArt(f,x,y,h,mode,profile,pose,dir)
  draw(f,pose and C.thunderFieldArt[pose] or C.thunderArt,x,y,h,mode,profile,pose=='dash' and dir>0)
 end
 function C.drawCompanionArt(f,s,a,mode,profile,id)
  local art=C.companionArt[id or s.companion]
  local left=a.dir<0 and art.left
  C.drawTallerHumanArt(f,left or art,a.x-s.camera,a.y,art.height,mode,profile,a.dir<0 and not left,nil,s.t)
 end
 local function watchtowerPose(e)
  if e.warning>0 then return e.hp>e.maxhp*.4 and 'brace' or 'raise' end
  if e.cd>3.04 then return 'swing' end
  if e.cd>2.68 then return 'stagger' end
  return 'idle'
 end

 local function drawWatchtowerSheet(f,s,e,profile)
  local player=s.actors[s.active]
  local direction=player and (player.x<e.x and -1 or 1) or (e.dir or 1)
  local flipped=direction<0
  local pose=watchtowerPose(e)
  local art=C.watchtowerSheetArt
  local body=art[pose]
  local shield=e.hp<=e.maxhp*.4 and art.scuffed or art.shield
  local center=e.x-s.camera
  local quality=profile=='h64c32' and 'h48c32' or profile
  local shift=pose=='brace' and 39 or pose=='raise' and 29 or 32
  local shieldX=center+direction*shift
  local shieldY=e.y-6+(pose=='stagger' and 6 or pose=='brace' and -6 or math.sin(s.t*4))
  if pose=='swing' then
   C.drawFieldDisplayArt(f,shield,center-direction*17,shieldY,58,'rect',quality,flipped)
  end
  C.drawFieldDisplayArt(f,body,center,e.y,body.box[4],'rect',quality,flipped)
  if pose~='swing' then
   C.drawFieldDisplayArt(f,shield,shieldX,shieldY,66,'rect',quality,flipped)
  end
  return pose
 end

 local quarryKeeperLights={
  idle={{.218,.322},{.795,.322}},
  dormant={{.291,.355},{.491,.318}},
  wake={{.326,.319},{.53,.275}},
  windup={{.28,.437},{.431,.372}},
  strike={{.751,.499},{.637,.367}},
  stagger={{.362,.303},{.554,.28}}
 }

 local function quarryKeeperPose(e,distance)
  if e.warning>0 then return 'windup' end
  if e.cd>3.03 then return 'strike' end
  if e.cd>2.68 then return 'stagger' end
  if distance<145 then return 'wake' end
  if distance>370 then return 'dormant' end
  return 'idle'
 end

 local function drawQuarryKeeperSheet(f,s,e,profile)
  local player=s.actors[s.active]
  local distance=player and math.abs(player.x-e.x) or 200
  local pose=quarryKeeperPose(e,distance)
  local art=C.quarryKeeperSheetArt[pose]
  local x=e.x-s.camera
  local width,height=art.box[3],art.box[4]
  local flip=player and player.x<e.x or false
  local quality=profile=='h64c32' and 'h48c32' or profile
  C.drawFieldDisplayArt(f,art,x,e.y,height,'rect',quality,flip)
  local startX=x-width*(flip and 1-art.anchorX or art.anchorX)
  local warmed=pose=='windup' or pose=='strike'
  for index,socket in ipairs(quarryKeeperLights[pose]) do
   local u,v=table.unpack(socket)
   local lx=startX+width*(flip and 1-u or u)
   local ly=e.y-height+height*v+math.sin(s.t*8+index*1.1)*.6
   local alpha=pose=='dormant' and .38 or pose=='stagger' and .54 or .91
   local outer=warmed and '#e48c25' or '#74ae31'
   local core=warmed and '#ffdc6b' or '#e5f797'
   f.draws[#f.draws+1]={kind='rect',x=lx-4,y=ly-5,w=8,h=10,color=outer,opacity=alpha}
   f.draws[#f.draws+1]={kind='rect',x=lx-2,y=ly-3,w=4,h=6,color=core,opacity=alpha}
  end
  return pose
 end

 function C.drawEnemyIdleArt(f,s,e,mode,profile)
  if e.spawnId=='mond-watchtower-1' then return drawWatchtowerSheet(f,s,e,profile) end
  if e.spawnId=='liyue-quarry-storage-keeper' then return drawQuarryKeeperSheet(f,s,e,profile) end
  local layout,art=C.enemyArtLayout[e.art],C.enemyIdleArt[e.art]
  if not (C.drawOrdinaryEnemyMotion and C.drawOrdinaryEnemyMotion(f,s,e,art,layout,mode,profile)) then
   draw(f,art,e.x-s.camera,e.y-layout.hover,layout.height,mode,profile,false)
  end
 end
 function C.drawDanukiArt(f,x,y,mode,profile) draw(f,C.danukiArt,x,y,56,mode,profile,false) end
 function C.drawFieldRegisvine(f,data,x,y,h,flip,pose,mode,profile)
  local art=data[pose]
  draw(f,art,x,y,pose=='idle' and h or art.profiles.legacy.height,mode,profile,flip)
 end
 function C.drawJadeplumeArt(f,x,y,h,flip,pose,mode,profile)
  local art=C.jadeplumeArt[pose] or C.jadeplumeArt.idle
  local height=art.profiles.legacy.height
  draw(f,art,x,y,height*h/C.jadeplumeArt.idle.profiles.legacy.height,mode,profile,flip)
 end
 local function gesture(now,at,length)
  local age=at and now-at
  return age and age>=0 and age<length and math.sin(math.pi*age/length)^2 or 0
 end
 local function nodPose(strength,reach,bow,lift)
  return function(u,v)
   local upper=(1-v)^2
   local hand=math.max(0,(u-.5)*2)*(1-v)
   return strength*(2*upper+reach*hand),strength*(bow*upper-lift*hand)
  end
 end
 local function drawTalkPose(f,art,x,y,mode,profile,s,at,reach,bow,lift)
  local h=art.profiles.legacy.height
  local amount=s and gesture(s.t,at,.86) or 0
  if amount>0 then
   C.drawBossPose(f,art,x,y,h,mode,profile,nodPose(amount,reach,bow,lift),nil,3)
  else
   local elapsed=s and s.t-(s.storyEnteredAt or s.t) or 0
   -- Keep the floor or seat anchor fixed during the resting motion.
   local breath=.008*(1-math.cos(elapsed*3.4))
   draw(f,art,x,y,h,mode,profile,false,nil,nil,nil,breath>0 and .28+breath or nil)
  end
 end
 function C.drawBennettArt(f,x,y,mode,profile,s)
  drawTalkPose(f,C.bennettArt,x,y,mode,profile,s,s and s.caveGuideGestureAt,11,7,17)
 end
 function C.drawNoelleArt(f,x,y,seated,mode,profile,s)
  local art=C.noelleArt[seated and 'seated' or 'standing']
  drawTalkPose(f,art,x,y,mode,profile,s,s and s.restNpcGestureAt,seated and 3 or 7,
               seated and 6 or 8,seated and 4 or 9)
 end
 function C.drawGuideGuestArt(f,art,x,y,h,mode,profile,flip,elapsed,duration)
  if elapsed and elapsed>0 and elapsed<duration then
   local stride=math.sin(elapsed*17)
   local function walk(u,v)
    local side=(u-.5)*2
    local leg=math.max(0,(v-.6)/.4)
    return stride*side*(7*leg+2*(1-v)), -math.max(0,stride*side)*4*leg
   end
   C.drawBossPose(f,art,x,y,h,mode,profile,walk,nil,3,flip)
   return
  end
  local greeting=elapsed and gesture(elapsed,duration,.82) or 0
  if greeting>0 then
   C.drawBossPose(f,art,x,y,h,mode,profile,nodPose(greeting,5,12,4),nil,3,flip)
  else
   draw(f,art,x,y,h,mode,profile,flip)
  end
 end
 function C.drawEmilieOfferingArt(f,s,actor,mode,profile)
  local amount=gesture(s.t,s.emilieGestureAt,.92)
  if amount==0 then
   C.drawCompanionArt(f,s,{x=actor.x,y=actor.y,dir=1},mode,profile,'emilie')
   return
  end
  local art=C.companionArt.emilie
  C.drawTallerHumanArt(f,art,actor.x-s.camera,actor.y,art.height,mode,profile,false,nil,s.t,
                       nodPose(amount,13,6,15),3)
 end
 function C.drawAmberArt(f,s,a,mode,profile,art) C.drawTallerHumanArt(f,art,a.x-s.camera,a.y,88,mode,profile,a.dir<0,nil,s.t) end
 function C.drawTravelerIdleArt(f,s,a,mode,profile) C.drawTallerHumanArt(f,C.travelerIdleArt[a.dir<0 and 'left' or 'right'],a.x-s.camera,a.y,88,mode,profile,false,nil,s.t) end
 function C.drawTravelerJumpArt(f,s,a,camera,mode,profile)
  if not C.travelerAirArt or s.storySwimming or s.toyDive or s.surfRound or s.springRun
     or a.grapple or (a.glide or 0)>0 or (a.dash or 0)>0 then return false end
  local shape,settle
  if a.ground then
   local age=a.jumpLandAt and s.t-a.jumpLandAt
   if not age or age<0 or age>=.14 then return false end
   shape,settle='land',ease((age-.06)/.08)
  elseif (a.jumpLiftAt and s.t-a.jumpLiftAt<.085) or a.vy<-370 then
   shape='lift'
  elseif a.vy<125 and a.drop<=0 then
   shape='apex'
  else
   shape='fall'
  end
  local art=C.travelerAirArt[a.dir<0 and 'left' or 'right'][shape]
  local height=art.height+(settle or 0)*5
  draw(f,art,a.x-camera,a.y,height,mode,profile)
  if mode~='rect' and a.light>0 then f.draws[#f.draws].glow=true end
  return true
 end
 function C.drawTravelerRunArt(f,s,a,mode,profile)
  local frames=C.travelerRunArt[a.dir<0 and 'left' or 'right']
  local phase=a.ground and math.floor((a.runDistance or 0)/16)%#frames or 0
  local art=frames[phase+1]
  -- The generated frames share a 100px scale, with small height changes during the stride.
  local h=phase==0 and 88 or 88*art.box[4]/100
  C.drawTallerHumanArt(f,art,a.x-s.camera,a.y,h,mode,profile,false,nil,s.t)
  if mode~='rect' and a.light>0 then f.draws[#f.draws].glow=true end
 end
 function C.drawArrayArt(f,b,mode,profile)
  draw(f,C.arrayArt,b.x,b.phase=='rocket' and 280 or b.phase=='down' and 480 or 465,b.phase=='down' and 90 or b.phase=='split' and 75 or 140,mode,profile,false)
 end
 function C.drawArrayPartArt(f,e,mode,profile)
  draw(f,C.arrayPartArt[e.part],e.x,480,({72,84,70,95})[e.part],mode,profile,(e.facing or -1)>0)
 end
 function C.drawArrayFieldArt(f,x,y,style,mode,profile,facing)
  local pose=C.arrayFieldArt[style]
  draw(f,pose,x,y,pose.profiles.legacy.height,mode,profile,style=='blade' and facing>0)
 end
end
