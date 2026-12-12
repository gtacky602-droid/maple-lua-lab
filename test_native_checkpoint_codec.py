"""Round-trip real Lua checkpoint shapes through the native text encoding.

Format 2 (R558) is written; format 1 (every save before R558) must still decode.
"""
import hashlib
import json
from pathlib import Path
import sys

import runtime


codec_path = Path(__file__).parent / 'native' / 'checkpoint-codec.lua'
lua, core = runtime.runtime()
# Match the supported subset of the game's Lua runtime.
lua.execute('string.pack=nil;string.unpack=nil')
codec = lua.execute(codec_path.read_text(encoding='utf-8'))
text = lua.execute(codec_path.with_name('checkpoint-text.lua').read_text(encoding='utf-8'))
client = lua.execute(codec_path.with_name('checkpoint-client.lua').read_text(encoding='utf-8'))
test_client = lua.execute((Path(__file__).parent / 'tools' / 'native_checkpoint_client_test.lua').read_text(encoding='utf-8'))
checkpoints = []
round_trip_lua = lua.eval("""function(codec, text, checkpoint)
 local bytes=assert(codec.encode(checkpoint))
 local head=bytes:sub(1,4)
 assert(head=='MPS\\3' or head=='MPS\\4')
 -- A format-1 save of the same checkpoint restores to the same table.
 local legacy=assert(codec.encode(checkpoint,true))
 assert(legacy:sub(1,4)=='MPS\\1' or legacy:sub(1,4)=='MPS\\2')
 assert(codec.encode(assert(codec.decode(legacy)))==bytes)
 local parts=assert(text.encode(bytes,9,500))
 assert(#parts==9 and text.decode(parts,9,500)==bytes)
 local restored=assert(codec.decode(text.decode(parts,9,500)))
 assert(codec.encode(restored)==bytes)
 local byte=bytes:byte(5) ~ 1
 assert(not codec.decode(bytes:sub(1,4)..string.char(byte)..bytes:sub(6)))
 parts[1]=parts[1]:sub(1,-4)..'xyz'
 assert(not text.decode(parts,9,500))
 assert(not text.encode(bytes,1,10))
 return restored,#bytes,#legacy
end""")


def round_trip(label, checkpoint):
    decoded, length, legacy = round_trip_lua(codec, text, checkpoint)
    assert runtime.native(decoded) == runtime.native(checkpoint), label
    checkpoints.append((label, length, legacy))


# Word list 1 is append-only: saved indices name these words for good.
source = codec_path.read_text(encoding='utf-8')
lines = source.split('local wordText=[==[\n', 1)[1].split('\n]==]', 1)[0].split('\n')
words, previous = [], ''
for line in lines:
    previous = previous[:ord(line[0]) - 32] + line[1:]
    words.append(previous)
WORDS_1 = (2369, '2c4071c60ed4c6ffa60fbe4bd5c949cdfb5c02a42a49c98b03be8ec92551f9d6')
assert hashlib.sha256('\n'.join(words[:WORDS_1[0]]).encode()).hexdigest() == WORDS_1[1]
assert len(set(words)) == len(words) == codec.wordCount
# Words appended after list 1 (never reorder): the Lv94 sword.
assert words[WORDS_1[0]:] == ['SW11'], words[WORDS_1[0]:]

# Tags 10 and 11 exist only in format 2, and a set step must move forward.
probe = lua.eval("""function(codec)
 local function framed(magic,payload)
  local hash=2166136261
  for i=1,#payload do hash=((hash~payload:byte(i))*16777619)&0xffffffff end
  local sum=''
  for i=0,3 do sum=sum..string.char((hash>>(8*i))&255) end
  return magic..sum..payload
 end
 local word='\\6\\1\\4\\1x\\10\\2'
 assert(codec.decode(framed('MPS\\3',word)).x=='SK01')
 assert(not codec.decode(framed('MPS\\1',word)))
 local set=codec.decode(framed('MPS\\3','\\11\\2\\1\\1\\1\\4\\5zz-zz'))
 assert(set and set['zz-zz']==true)
 local n=0 for _ in pairs(set) do n=n+1 end
 assert(n==3)
 assert(not codec.decode(framed('MPS\\3','\\11\\2\\1\\0\\0')))
 assert(not codec.decode(framed('MPS\\1','\\11\\1\\1\\0')))
 local mixed={['zz-zz']=true}
 for i=1,3 do mixed[assert(codec.decode(framed('MPS\\3','\\6\\1\\2\\2\\10'..string.char(2*i))))[1]]=true end
 assert(codec.encode(mixed):sub(1,4)=='MPS\\3')
 return true
end""")
assert probe(codec)

session = core.new(8)
core.action(session, 'story_start')
assert core.setContentLevelCap(session, 200)  # native level cap since R557 (was 80)
round_trip('new adventure', core.checkpoint(session))
assert test_client(codec, text, client, core.checkpoint(session))

# Both signed 32-bit transport words and larger integer checkpoint values matter.
round_trip('scalar types', lua.eval("""{
 name='スメール', empty='', boolean=false, ok=true, delay=0.375,
 t={[-5]=true, [4]='スメール', [1]='', [2]=2147483647, [3]=-2147483648},
 large=9223372036854775807, negative=-9223372036854775807-1,
 tiny=2^-1074,largeFloat=0x1.fffffffffffffp1023,negativeZero=-0.0,
}"""))
bad = lua.eval('function() local t={} t.self=t return t end')()
assert codec.encode(bad)[0] is None
assert codec.encode(lua.eval('{ time=math.huge }'))[0] is None
assert codec.encode(lua.eval('{ [true]=0 }'))[0] is None

for filename in sys.argv[1:]:
    path = Path(filename)
    checkpoint = lua.table_from(json.loads(path.read_text(encoding='utf-8')), recursive=True)
    round_trip(path.name, checkpoint)
    assert test_client(codec, text, client, checkpoint)

for label, size, legacy in checkpoints:
    print(f'{label}: {size} checkpoint bytes (format 1: {legacy})')
