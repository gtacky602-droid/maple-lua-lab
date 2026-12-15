local atlasUi={}
function atlasUi.count(str)
 local n=0
 for pos=1,#str do local b=str:byte(pos);if b<128 or b>=192 then n=n+1 end end
 return n
end
function atlasUi.width(str)
 local w=0
 for pos=1,#str do local b=str:byte(pos);if b<128 then w=w+9.5 elseif b>=192 then w=w+18 end end
 return w
end
function atlasUi.trim(name,g)
 local nation=ctx.geo[0].areas[g.tier==1 and g.index or g.parent or 0]
 for _,prefix in ipairs({nation and nation[1] or '',g.name}) do
  if prefix~='' and name:sub(1,#prefix+3)==prefix..'・' and #name>#prefix+3 then name=name:sub(#prefix+4) end
 end
 return name
end
function atlasUi.list(g)
 if g.list then return g.list end
 local list={}
 if g.child then
  local a=g.child;list[#list+1]={name=a[1],geo=a[2],lo=a[5],hi=a[6],tag=a[7]}
 end
 if (g.tier or 0)<2 then
  for _,a in ipairs(g.areas) do
   list[#list+1]={name=a[1],geo=a[2],x=a[3] or nil,y=a[4] or nil,lo=a[5],hi=a[6],tag=a[7] or a[1]}
  end
 else
  for _,p in ipairs(g.pins) do
   if g.higher or (p[8] and p[8]~='') then
    local n=#list+1
    local name=atlasUi.trim(p[3],g)
    local at=not g.higher and (p[9] or {p[1],p[2]-5.5}) or nil
    list[n]={pin=p,name=name,x=at and at[1] or nil,y=at and at[2] or nil,tag=n..' '..shortText(name,n<10 and 5 or 4)}
   end
  end
 end
 g.list=list
 return list
end
function atlasUi.visits(index)
 local seen,total=0,0
 local visited=s.story and s.story.visited or {}
 local m=ctx.geoMeta and ctx.geoMeta[index]
 if m then
  for _,id in ipairs(m.ids) do total=total+1;if visited[id] then seen=seen+1 end end
  return seen,total
 end
 for _,p in ipairs(ctx.geo[index].pins) do
  total=total+1
  if visited[p[4]] then seen=seen+1 end
 end
 return seen,total
end
function atlasUi.here()
 if not atlasUi.where then
  atlasUi.where={}
  if ctx.geoMeta then
   for index,m in pairs(ctx.geoMeta) do
    if m.t==2 then for _,id in ipairs(m.ids) do atlasUi.where[id]={m.p,index} end end
   end
  else
   for index,g in pairs(ctx.geo) do
    if g.tier==2 then for _,p in ipairs(g.pins) do atlasUi.where[p[4]]={g.parent,index} end end
   end
  end
 end
 return atlasUi.where[s.story and s.story.node or ''] or {}
end
function atlasUi.rowText(item,page,pages,per)
 if item.more then return '次の'..per..'件 →　'..(page+1)..'/'..pages end
 if item.geo then
  local seen,total=atlasUi.visits(item.geo)
  local here=atlasUi.here()
  local mark=(here[1]==item.geo or here[2]==item.geo) and '現在地　' or ''
  local range='　Lv.'..item.lo..'–'..item.hi
  local text=mark..item.name..range..'　訪問 '..seen..'/'..total
  if atlasUi.width(text)>390 then text=mark..item.name..range..'　'..seen..'/'..total end
  if atlasUi.width(text)>390 then text=mark..shortText(item.name,9)..range..'　'..seen..'/'..total end
  return text
 end
 local p=item.pin
 local visited=s.story and s.story.visited and s.story.visited[p[4]]
 local text=item.tag:match('^%d+')..'　'..item.name..'　Lv.'..p[6]..(visited and '' or '　未到達')
 if atlasUi.width(text)>390 then text=item.tag:match('^%d+')..'　'..shortText(item.name,10)..'　Lv.'..p[6]..(visited and '' or '　未') end
 return text
end
function atlasUi.sibling(step)
 local g=ctx.geo[hud.region or 0]
 if g.tier==1 then return (hud.region-1+step)%8+1 end
 if g.tier==2 then
  local areas=ctx.geo[g.parent].areas
  local at=1
  for i,a in ipairs(areas) do if a[2]==hud.region then at=i end end
  return areas[(at-1+step)%#areas+1][2]
 end
 return 0
end
