if p[3]=='orderedSpatial' then
 local palette,groups={},{}
 local colors,flags,count=bytes[1],bytes[2],bytes[3]+256*bytes[4]
 for k=1,colors do
  local at=2+3*k
  palette[k]=string.format('#%02x%02x%02x',bytes[at],bytes[at+1],bytes[at+2])
  groups[k]={}
 end
 groups[colors+1]={}
 local start=4+3*colors
 assert(#bytes==start+5*count)
 for plane=0,4 do
  if flags&(1<<plane)~=0 then
   local a=start+plane*count
   for i=a+2,a+count do bytes[i]=(bytes[i]+bytes[i-1])%256 end
  end
 end
 local pos=0
 for i=start+1,start+count do
  pos=pos+bytes[i]+256*bytes[i+count]
  local tag=bytes[i+4*count]
  local group=groups[math.min(tag+1,colors+1)]
  group[#group+1]={pos%p[1],pos//p[1],bytes[i+2*count]+1,bytes[i+3*count]+1,palette[tag%colors+1]}
 end
 local runs={}
 for _,g in ipairs(groups) do for _,rect in ipairs(g) do runs[#runs+1]=rect end end
 local obj={width=p[1],height=p[2],runs=runs};cache[id]=obj;return obj
end
