-- Binary encoding of a Lua checkpoint for stage storage.
-- The archive schema and migration remain the responsibility of C.restore.
local Codec={}
local maxDepth=24
local maxEntries=16384
local maxBytes=65536
local magic='MPS\1'
local compressedMagic='MPS\2'

-- The game Lua runtime does not expose string.pack or string.unpack.
local function littleEndian(value,count)
 local out={}
 for i=1,count do
  out[i]=string.char(value&255)
  value=value>>8
 end
 return table.concat(out)
end

local function readLittleEndian(bytes,at,count)
 assert(at+count-1<=#bytes,'truncated checkpoint integer')
 local value=0
 for i=0,count-1 do value=value|(bytes:byte(at+i)<<(8*i)) end
 return value,at+count
end

local doubleFraction=2^52
local smallestNormal=2^-1022
local smallestSubnormal=2^-1074

local function doubleBits(number)
 local negative=number<0 or (number==0 and 1/number<0)
 local magnitude=math.abs(number)
 local exponent,fraction=0,0
 if magnitude>=smallestNormal then
  local power=math.min(1023,math.floor(math.log(magnitude,2)))
  local scale=2^power
  if magnitude<scale then power,scale=power-1,scale/2
  elseif magnitude>=2*scale then power,scale=power+1,scale*2 end
  exponent=power+1023
  fraction=math.tointeger((magnitude/scale-1)*doubleFraction)
 elseif magnitude>0 then
  fraction=math.tointeger(magnitude/smallestSubnormal)
 end
 assert(fraction and fraction>=0 and fraction<doubleFraction,'invalid checkpoint number')
 return ((negative and 1 or 0)<<63)|(exponent<<52)|fraction
end

local function unpackDouble(bits)
 local exponent=(bits>>52)&0x7ff
 local fraction=bits&0xfffffffffffff
 assert(exponent<2047,'invalid checkpoint number')
 local magnitude
 if exponent==0 then magnitude=fraction*smallestSubnormal
 else magnitude=(1+fraction/doubleFraction)*2^(exponent-1023) end
 if bits<0 then return -magnitude end
 return magnitude
end

local function varint(n)
 local bytes={}
 repeat
  local chunk=n&0x7f
  n=n>>7
  bytes[#bytes+1]=string.char(n==0 and chunk or chunk|0x80)
 until n==0
 return table.concat(bytes)
end

local function checksum(bytes)
 local hash=2166136261
 for i=1,#bytes do hash=((hash~bytes:byte(i))*16777619)&0xffffffff end
 return hash
end

-- A flag byte describes up to eight literals or references. The latter use
-- a 12-bit backward distance and a 4-bit match length, biased by 1 and 3.
local function compress(bytes)
 local out,latest,previous={}, {}, {}
 local at=1
 while at<=#bytes do
  local flags,parts=0,{}
  for bit=0,7 do
   if at>#bytes then break end
   local key=bytes:sub(at,at+2)
   local candidate=latest[key]
   local best=0
   local used=1
   if #key==3 then
    for _=1,6 do
     if not candidate or at-candidate>4096 then break end
     local length=3
     while length<18 and at+length<=#bytes and bytes:byte(at+length)==bytes:byte(candidate+length) do
      length=length+1
     end
     if length>used then used,best=length,candidate end
     if used==18 then break end
     candidate=previous[candidate]
    end
   end
   if best>0 then
    flags=flags|(1<<bit)
    parts[#parts+1]=littleEndian(((at-best-1)<<4)|(used-3),2)
   else
    parts[#parts+1]=bytes:sub(at,at)
   end
   for i=at,math.min(at+used-1,#bytes-2) do
    local prefix=bytes:sub(i,i+2)
    previous[i],latest[prefix]=latest[prefix],i
   end
   at=at+used
  end
  out[#out+1]=string.char(flags)..table.concat(parts)
 end
 return table.concat(out)
end

local function decompress(bytes,expected)
 assert(expected>0 and expected<=maxBytes,'invalid checkpoint expansion size')
 local out,at={},1
 while #out<expected do
  local flags=assert(bytes:byte(at),'truncated checkpoint flags')
  at=at+1
  for bit=0,7 do
   if #out==expected then break end
   if flags&(1<<bit)==0 then
    assert(at<=#bytes,'truncated checkpoint literal')
    out[#out+1]=bytes:sub(at,at)
    at=at+1
   else
    local ref
    ref,at=readLittleEndian(bytes,at,2)
    local distance,length=(ref>>4)+1,(ref&15)+3
    assert(distance<=#out and #out+length<=expected,'invalid checkpoint reference')
    for _=1,length do out[#out+1]=out[#out+1-distance] end
   end
  end
 end
 assert(at==#bytes+1,'extra checkpoint compressed data')
 return table.concat(out)
end

local function encode(root)
 assert(type(root)=='table','checkpoint must be a table')
 local out,strings,seen,shapes={},{},{},{}
 local size,entryCount,stringCount,shapeCount=0,0,0,0
 local function write(bytes)
  size=size+#bytes
  assert(size<=maxBytes,'checkpoint is too large')
  out[#out+1]=bytes
 end
 local function value(v,depth)
  assert(depth<=maxDepth,'checkpoint is too deep')
  local kind=type(v)
  if kind=='number' then
   if math.type(v)=='integer' then
    if v>=-2147483648 and v<=2147483647 then
     write('\2'..varint(v<0 and -2*v-1 or 2*v))
    else
     write('\7'..littleEndian(v,8))
    end
   else
    assert(v==v and math.abs(v)<math.huge,'invalid checkpoint number')
    write('\3'..littleEndian(doubleBits(v),8))
   end
  elseif kind=='string' then
   local index=strings[v]
   if index then
    write('\5'..varint(index))
   else
    stringCount=stringCount+1
    strings[v]=stringCount
    write('\4'..varint(#v)..v)
   end
  elseif kind=='boolean' then
   write(v and '\1' or '\0')
  else
   assert(kind=='table' and not seen[v],'invalid checkpoint value')
   seen[v]=true
   local keys={}
   for key in pairs(v) do
    assert(type(key)=='string' or math.type(key)=='integer','invalid checkpoint key')
    entryCount=entryCount+1
    assert(entryCount<=maxEntries,'checkpoint has too many fields')
    keys[#keys+1]=key
   end
   table.sort(keys,function(a,b)
    if type(a)==type(b) then return a<b end
    return type(a)=='number'
   end)
   if #keys>0 and type(keys[1])=='string' then
    local signature={}
    for i,key in ipairs(keys) do signature[i]=varint(#key)..key end
    local name=table.concat(signature)
    local index=shapes[name]
    if index then
     write('\9'..varint(index))
    else
     shapeCount=shapeCount+1
     shapes[name]=shapeCount
     write('\8'..varint(#keys))
     for _,key in ipairs(keys) do value(key,depth+1) end
    end
    for _,key in ipairs(keys) do value(v[key],depth+1) end
   else
    write('\6'..varint(#keys))
    for _,key in ipairs(keys) do
     value(key,depth+1)
     value(v[key],depth+1)
    end
   end
   seen[v]=nil
  end
 end
 value(root,0)
 local payload=table.concat(out)
 local packed=compress(payload)
 local sum=littleEndian(checksum(payload),4)
 if #packed+4<#payload then
  return compressedMagic..sum..littleEndian(#payload,4)..packed
 end
 return magic..sum..payload
end

local function decode(bytes)
 assert(#bytes>=10 and #bytes<=maxBytes+8,'unsupported checkpoint encoding')
 local expected=readLittleEndian(bytes,5,4)
 local head=bytes:sub(1,4)
 if head==compressedMagic then
  assert(#bytes>=14,'truncated checkpoint header')
  bytes=decompress(bytes:sub(13),readLittleEndian(bytes,9,4))
 else
  assert(head==magic,'unsupported checkpoint encoding')
  bytes=bytes:sub(9)
 end
 assert(checksum(bytes)==expected,'checkpoint checksum mismatch')
 local at,entryCount=1,0
 local strings,shapes={},{}
 local function byte()
  local result=assert(bytes:byte(at),'truncated checkpoint')
  at=at+1
  return result
 end
 local function readVarint()
  local result=0
  for shift=0,28,7 do
   local b=byte()
   result=result|((b&0x7f)<<shift)
   if b<128 then
    assert(result<=0xffffffff,'checkpoint integer out of range')
    return result
   end
  end
  error('invalid checkpoint integer')
 end
 local function value(depth)
  assert(depth<=maxDepth,'checkpoint is too deep')
  local tag=byte()
  if tag==0 then return false end
  if tag==1 then return true end
  if tag==2 then
   local n=readVarint()
   return n&1==0 and n//2 or -(n//2)-1
  end
  if tag==3 or tag==7 then
   local bits
   bits,at=readLittleEndian(bytes,at,8)
   if tag==7 then return bits end
   return unpackDouble(bits)
  end
  if tag==4 then
   local length=readVarint()
   assert(at+length<=#bytes+1,'truncated checkpoint string')
   local str=bytes:sub(at,at+length-1)
   at=at+length
   strings[#strings+1]=str
   return str
  end
  if tag==5 then return assert(strings[readVarint()],'invalid checkpoint string reference') end
  local keys,count
  if tag==9 then
   keys=assert(shapes[readVarint()],'invalid checkpoint record type')
   count=#keys
  else
   assert(tag==6 or tag==8,'invalid checkpoint tag')
   count=readVarint()
  end
  entryCount=entryCount+count
  assert(entryCount<=maxEntries,'checkpoint has too many fields')
  local t={}
  if tag==8 then
   keys={}
   for i=1,count do
    local key=value(depth+1)
    assert(type(key)=='string','invalid checkpoint record key')
    keys[i]=key
   end
   shapes[#shapes+1]=keys
  end
  for i=1,count do
   local key=keys and keys[i] or value(depth+1)
   assert(type(key)=='string' or math.type(key)=='integer','invalid checkpoint key')
   assert(t[key]==nil,'duplicate checkpoint key')
   t[key]=value(depth+1)
  end
  return t
 end
 local root=value(0)
 assert(type(root)=='table' and at==#bytes+1,'invalid checkpoint envelope')
 return root
end

function Codec.encode(checkpoint)
 local ok,bytes=pcall(encode,checkpoint)
 if not ok then return nil,bytes end
 return bytes
end

function Codec.decode(bytes)
 if type(bytes)~='string' then return nil,'invalid checkpoint data' end
 local ok,checkpoint=pcall(decode,bytes)
 if not ok then return nil,checkpoint end
 return checkpoint
end

return Codec
