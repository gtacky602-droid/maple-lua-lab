 local show=menuOpen and section=='map' and not workshop and not hud.config
 hud.Atlas:SetVisible(show)
 if show then
  local region=hud.region or 0
  local g=ctx.geo[region]
  local tier=g.tier or 0
  local list=atlasUi.list(g)
  local per=#list>8 and 7 or 8
  local pages=math.max(1,math.ceil(#list/per))
  local page=(hud.listPage or 0)%pages
  if region~=hud.geoDrawn then
   hud.geoDrawn=region;hud.geoStamp=nil
   local used=0
   local active={}
   for row=0,99 do
    local source=g.rows[row+1];local after={};local col=0
    while col<180 do
     local first=col;local shade=source:byte(col+1)-47
     repeat col=col+1 until col>=180 or source:byte(col+1)-47~=shade
     local key=first..'/'..col..'/'..shade
     local run=active[key]
     if not run then used=used+1;run={top=row,control=ctl('Atlas','Tile'..used)};run.control:SetVisible(true);run.control.imageColor=color(g.palette[shade])end
     after[key]=run
     run.control:SetSizeDelta((col-first)*4.7+.1,(row-run.top+1)*4.45+.1)
     run.control:SetAnchoredPosition(-580+(first+col)*2.35,252-(row+run.top+1)*2.225)
    end
    active=after
   end
   for i=used+1,(hud.usedTiles or 4508)do ctl('Atlas','Tile'..i):SetVisible(false)end
   hud.usedTiles=used
   for i=1,199 do
    local pin=ctl('Atlas','Pin'..i);local p=g.pins[i];pin:SetVisible(p~=nil)
    if p then pin:SetAnchoredPosition(-580+p[1]*4.7,252-p[2]*4.45) end
   end
   ctl('Atlas','City'):SetVisible(false);ctl('Atlas','Lake'):SetVisible(false)
  end
  local stamp=region..'/'..page..'/'..tostring(hud.picked and hud.picked[4])..'/'..tostring(s.story and s.story.node)
  if stamp~=hud.geoStamp then
   hud.geoStamp=stamp
   for i=1,199 do
    local p=g.pins[i]
    if p then
     local shade=(s.story and s.story.node==p[4]) and '#ff865a' or (hud.picked==p and '#ffffff') or ((p[8] and p[8]~='') and '#ffd995' or '#9fb6b2')
     ctl('Atlas','Pin'..i):GetChild('Core').imageColor=color(shade)
    end
   end
   hud.rows={}
   for i=1,8 do
    local item=nil
    if i<=per then item=list[page*per+i] end
    if i==8 and pages>1 then item={more=true} end
    hud.rows[i]=item or false
    local row=ctl('Atlas','Realm'..i);row:SetVisible(item~=nil)
    local mark=ctl('Atlas','WorldPin'..i)
    local tagged=false
    if item then
     local text=atlasUi.rowText(item,page,pages,per)
     local label=row:GetChild('Label')
     label.fontSize=atlasUi.width(text)>300 and 12 or 15
     label.text=text
     if item.x then
      tagged=true
      mark:SetAnchoredPosition(-580+item.x*4.7,252-item.y*4.45)
      local tag=mark:GetChild('Label')
      local wide=atlasUi.width(item.tag)
      tag.fontSize=wide<=92 and 15 or wide<=124 and 11 or 9
      tag.text=item.tag
     end
    end
    mark:SetVisible(tagged)
   end
   for i=1,3 do
    local gate=tier==1 and g.gates and g.gates[i]
    local sign=ctl('Atlas','Gate'..i);sign:SetVisible(gate and true or false)
    if gate then
     sign:SetAnchoredPosition(-580+84,252-24-(i-1)*38)
     sign:GetChild('Label').text=shortText(ctx.geo[0].areas[gate][1],6)..'へ'
    end
   end
   ctl('Atlas','West'):SetVisible(tier~=0);ctl('Atlas','East'):SetVisible(tier~=0)
   ctl('Atlas','West'):GetChild('Label').text=tier==2 and '前の地域' or '前の国'
   ctl('Atlas','East'):GetChild('Label').text=tier==2 and '次の地域' or '次の国'
   ctl('Atlas','Home'):SetVisible(tier~=0)
   ctl('Atlas','Home'):GetChild('Label').text=tier==2 and '← 国の地図' or '← 全体図'
   ctl('Atlas','More'):SetVisible(tier~=0);ctl('Atlas','Travel'):SetVisible(tier~=0 and hud.picked~=nil)
  end
  local range=tier~=0 and ('　Lv.'..g.lo..'–'..g.hi) or ''
  write('Atlas','Area',tier==0 and '旅路の地図　｜　テイワット全体図' or tier==1 and ('旅路の地図　｜　全体図 → '..g.name..range) or ('旅路の地図　｜　'..ctx.geo[0].areas[g.parent][1]..' → '..g.name..range))
  local p=hud.hoverPin or hud.picked
  if p then
   local roads=p[5];local page=hud.roadPage or 1
   write('Atlas','Place',hud.travelNotice or (p[3]..'　Lv.'..p[6]..(#roads>0 and '　→　'..roads[(page-1)%#roads+1]..'　'..((page-1)%#roads+1)..'/'..#roads or '')))
   local enemies=p[7];local start=math.min(hud.mobPage or 1,math.max(1,#enemies))
   write('Atlas','Enemies',#enemies==0 and '出現データなし' or '出現　'..table.concat(enemies,'　／　',start,math.min(#enemies,start+2)))
  else
   write('Atlas','Place',tier==0 and '国を選ぶと、その国の地図を開きます' or tier==1 and '右の一覧か地図上の名前から、地域・島を選ぶと拡大します' or '右の一覧からワープ地点を選び、「移動」を押します')
   write('Atlas','Enemies',tier==0 and '' or '訪問＝訪れた地点の数 ／ この地図にある地点の数')
  end

 end
