if paintRecipe then
 local order,repairs=paintRecipe[1],paintRecipe[2]
 local width,height=p[1],p[2]
 local rank,byColor={},{}
 for n,c in ipairs(order) do rank[c]=n;byColor[p[3][c]]={} end
 for _,r in ipairs(runs) do local list=byColor[r[5]];list[#list+1]=r end
 local result={}
 local stride=width+1
 local blocked={}
 for x=0,width do blocked[x]=0 end
 for n,c in ipairs(order) do
  for y=1,height do
   local count=0
   blocked[y*stride]=0
   for x=1,width do
    if (rank[bytes[(y-1)*width+x]] or 0)<n then count=count+1 end
    local i=y*stride+x
    blocked[i]=count+blocked[i-stride]
   end
  end
  local label=p[3][c]
  local group=byColor[label]
  for i=1,#group do
   local run=group[i]
   if run then
    local x,y,r,b=run[1],run[2],run[1]+run[3],run[2]+run[4]
    for j=i+1,#group do
     local other=group[j]
     if other then
      local a,t=math.min(x,other[1]),math.min(y,other[2])
      local q,z=math.max(r,other[1]+other[3]),math.max(b,other[2]+other[4])
      if blocked[z*stride+q]-blocked[z*stride+a]==blocked[t*stride+q]-blocked[t*stride+a] then
       x,y,r,b=a,t,q,z;group[j]=false
      end
     end
    end
    result[#result+1]={x,y,r-x,b-y,label}
   end
  end
 end
 for _,i in ipairs(repairs) do result[#result+1]=runs[i] end
 runs=result
end
