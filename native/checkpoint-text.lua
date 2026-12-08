-- Pack 14 bits per BMP character in the unified CJK block. Keeping the
-- archive in Unicode text lets native string slots carry exact binary values.
local Text={}
local first=0x4e00
local span=0x4000

local function character(value)
 local code=first+value
 return string.char(0xe0|(code>>12),0x80|((code>>6)&63),0x80|(code&63))
end

function Text.encode(bytes,count,limit)
 local prefix=tostring(#bytes)..':'
 local bits,buffer=0,0
 local parts,current={},{}
 local available=limit-#prefix

 local function push(code)
  if #current==available then
   parts[#parts+1]=table.concat(current)
   current={}
   available=limit
  end
  current[#current+1]=character(code)
 end

 for i=1,#bytes do
  buffer=(buffer<<8)|bytes:byte(i)
  bits=bits+8
  if bits>=14 then
   bits=bits-14
   push(buffer>>bits)
   buffer=buffer&((1<<bits)-1)
  end
 end
 if bits>0 then push(buffer<<(14-bits)) end
 parts[#parts+1]=table.concat(current)
 parts[1]=prefix..parts[1]
 if #parts>count then return nil,'checkpoint exceeds native storage' end
 for i=#parts+1,count do parts[i]='' end
 return parts
end

function Text.decode(parts,count,limit)
 if #parts~=count or type(parts[1])~='string' then return nil end
 local prefix,offset=parts[1]:match('^(%d+):()')
 local length=prefix and math.tointeger(tonumber(prefix))
 if not length or length<1 or length>count*limit*14//8 then return nil end
 local total,buffer,bits,out=0,0,0,{}
 local needed=(length*8+13)//14
 for i=1,count do
  local part=parts[i]
  local start=i==1 and offset or 1
  if type(part)~='string' then return nil end
  local suffix=#part-start+1
  if suffix%3~=0 or suffix//3+start-1>limit then return nil end
  for j=start,#part,3 do
   local a,b,c=part:byte(j,j+2)
   if a<0xe0 or a>0xef or b<0x80 or b>0xbf or c<0x80 or c>0xbf then return nil end
   local code=((a&15)<<12)|((b&63)<<6)|(c&63)
   if code<first or code>=first+span then return nil end
   buffer=(buffer<<14)|(code-first)
   bits=bits+14
   total=total+1
   while bits>=8 and #out<length do
    bits=bits-8
    out[#out+1]=string.char(buffer>>bits)
    buffer=buffer&((1<<bits)-1)
   end
   if total>needed then return nil end
  end
 end
 if #out~=length or total~=needed or buffer~=0 then return nil end
 return table.concat(out)
end

return Text
