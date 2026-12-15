local function selectRegion(i)
 hud.region=i;hud.listPage=0;hud.hoverPin=nil;hud.picked=nil;hud.travelNotice=nil;hud.mobPage=1;hud.roadPage=1
end
local click=Enum.CursorEventType.CursorClick
for i=1,8 do
 local index=i
 local function choose()
  local item=hud.rows and hud.rows[index]
  if not item then return end
  if item.more then hud.listPage=(hud.listPage or 0)+1
  elseif item.geo then selectRegion(item.geo)
  else
   hud.roadPage=1;hud.picked=item.pin;hud.travelNotice=nil;hud.mobPage=1;ctl('Atlas','Travel'):SetVisible(true)
   for n,m in ipairs(maps)do if m.id==item.pin[4] then selectedMap=n;break end end
  end
 end
 ctl('Atlas','Realm'..i):AddCursorEventListener(click,choose);ctl('Atlas','WorldPin'..i):AddCursorEventListener(click,choose)
end
ctl('Atlas','Travel'):AddCursorEventListener(click,function()if hud.picked and hud.region~=0 then use()end end)
for i=1,3 do local index=i;ctl('Atlas','Gate'..i):AddCursorEventListener(click,function()
 local g=ctx.geo[hud.region or 0];local gate=g.tier==1 and g.gates and g.gates[index];if gate then selectRegion(gate)end
end)end
ctl('Atlas','Home'):AddCursorEventListener(click,function()selectRegion(ctx.geo[hud.region or 0].parent or 0)end)
ctl('Atlas','ExitAtlas'):AddCursorEventListener(click,function()setMenu(false)end)
ctl('Atlas','West'):AddCursorEventListener(click,function()selectRegion(atlasUi.sibling(-1))end)
ctl('Atlas','East'):AddCursorEventListener(click,function()selectRegion(atlasUi.sibling(1))end)
ctl('Atlas','More'):AddCursorEventListener(click,function()
 local p=hud.picked or hud.hoverPin
 if p and #p[7]>0 then hud.mobPage=(hud.mobPage or 1)+3;if hud.mobPage>#p[7] then hud.mobPage=1 end end
end)
for i=1,199 do
 local index=i;local hit=ctl('Atlas','Pin'..i):GetChild('Hit')
 local function point()return ctx.geo[hud.region or 0].pins[index]end
 hit:AddCursorEventListener(Enum.CursorEventType.CursorEnter,function()hud.hoverPin=point();hud.mobPage=1 end)
 hit:AddCursorEventListener(Enum.CursorEventType.CursorExit,function()if hud.hoverPin==point() then hud.hoverPin=nil end end)
 hit:AddCursorEventListener(click,function()
  local p=point();if not p then return end
  hud.roadPage=(p==hud.picked and #p[5]>0) and (hud.roadPage%#p[5]+1) or 1
  hud.picked=p;hud.travelNotice=nil;hud.mobPage=1;ctl('Atlas','Travel'):SetVisible(true)
  for n,m in ipairs(maps)do if m.id==p[4] then selectedMap=n;break end end
 end)
end
