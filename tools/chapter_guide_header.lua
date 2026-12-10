local paintRecipe
if p[3]=='paintGuide' then
 local limit=#bytes
 local colors=bytes[limit]
 local start=3*colors+p[1]*p[2]
 local order,repairs={},{}
 for i=1,colors do order[i]=bytes[start+i] end
 local size=bytes[limit-2]+256*bytes[limit-1]
 local finish=limit-3-size
 local guide={}
 for i=1,size do guide[i]=bytes[finish+i] end
 local index=0
 for i=start+colors+1,finish do
  index=index+bytes[i]
  if bytes[i]<255 then repairs[#repairs+1]=index end
 end
 for i=start+1,limit do bytes[i]=nil end
 paintRecipe={order,repairs,guide}
 p={p[1],p[2],colors}
end
