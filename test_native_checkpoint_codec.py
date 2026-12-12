"""Round-trip real Lua checkpoint shapes through the native text encoding."""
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
 local parts=assert(text.encode(bytes,9,500))
 assert(#parts==9 and text.decode(parts,9,500)==bytes)
 local restored=assert(codec.decode(text.decode(parts,9,500)))
 assert(codec.encode(restored)==bytes)
 local byte=bytes:byte(5) ~ 1
 assert(not codec.decode(bytes:sub(1,4)..string.char(byte)..bytes:sub(6)))
 parts[1]=parts[1]:sub(1,-4)..'xyz'
 assert(not text.decode(parts,9,500))
 assert(not text.encode(bytes,1,10))
 return restored,#bytes
end""")


def round_trip(label, checkpoint):
    decoded, length = round_trip_lua(codec, text, checkpoint)
    assert runtime.native(decoded) == runtime.native(checkpoint), label
    checkpoints.append((label, length))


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

for label, size in checkpoints:
    print(f'{label}: {size} checkpoint bytes')
