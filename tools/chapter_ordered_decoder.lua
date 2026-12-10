if p[3]=='ordered5' then
 local palette,flags,count={},bytes[2],bytes[3]+256*bytes[4]
 for k=1,bytes[1] do
  local at=2+3*k
  palette[k]=string.format('#%02x%02x%02x',bytes[at],bytes[at+1],bytes[at+2])
 end
 local at=4+3*#palette
 assert(#bytes==at+5*count)
 local runs={}
 for k=1,count do runs[k]={} end
 for plane=0,4 do
  local last=0
  local diff=flags&(1<<plane)~=0
  for k=1,count do
   at=at+1
   local v=bytes[at]
   if diff then v=(v+last)%256;last=v end
   if plane==4 then runs[k][5]=palette[v+1]
   elseif plane>1 then runs[k][plane+1]=v+1
   else runs[k][plane+1]=v end
  end
 end
 local obj={width=p[1],height=p[2],runs=runs};cache[id]=obj;return obj
end
