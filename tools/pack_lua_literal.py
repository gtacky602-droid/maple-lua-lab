"""Replace one Lua literal expression in a stage script by a readTable string with the same value.

The editor's stage-save size counts script bytes (tools/stage_save_size.py), so long table or
string literals are stored deflated, as the atlas tables are (tools/pack_geo_tables.py). The
expression is the text strictly between <start> and <end>, which must each occur once. It is
evaluated by Lua, encoded with the tags MapleCodec readTable reads, decoded again with the shipped
MapleCodec and compared value by value (keys, string bytes, integer/float subtype).

usage: pack_lua_literal.py <MapleCodec.lua> <in.lua> <out.lua> <start> <end> <call>
<call> is the readTable function as the script reaches it, e.g. readTable or ctx.readTable.
Line endings are normalised to LF.
"""
import sys
import zlib
from pathlib import Path

from lupa.lua53 import LuaRuntime

from pack_geo_tables import Encoder, pack_variable

SAME = b'''function __same(a,b,path)
 if type(a)~=type(b) then error(path..': type') end
 if type(a)=='number' and (math.type(a)~=math.type(b) or a~=b) then error(path..': number') end
 if type(a)~='table' then if a~=b then error(path..': value') end return end
 for k,v in pairs(a) do __same(v,b[k],path..'.'..tostring(k)) end
 for k in pairs(b) do if a[k]==nil then error(path..'.'..tostring(k)..': extra') end end
end'''


def pack(lua, codec, expression):
    value = lua.execute(b'return ' + expression.encode('utf-8'))
    enc = Encoder(lua)
    enc.put(value)
    comp = zlib.compressobj(9, zlib.DEFLATED, -15, 9)
    packed = pack_variable(comp.compress(bytes(enc.out)) + comp.flush())
    ctx = lua.eval('{}')
    lua.execute(b'function __run(code,ctx) assert(load(code,"codec","t",_ENV))()(ctx) end')
    lua.globals().__run(codec, ctx)
    lua.execute(SAME)
    lua.globals().__same(value, ctx.readTable(packed.encode('ascii')), b'value')
    return packed


def main():
    codec, src, dst, start, end, call = sys.argv[1:7]
    text = Path(src).read_bytes().decode('utf-8').replace('\r\n', '\n')
    assert text.count(start) == 1, start
    a = text.index(start) + len(start)
    assert text.count(end, a) >= 1 and text.count(end) == 1, end
    b = text.index(end, a)
    lua = LuaRuntime(unpack_returned_tuples=True, encoding=None)
    packed = pack(lua, Path(codec).read_bytes(), text[a:b])
    out = text[:a] + f'{call}("{packed}")' + text[b:]
    Path(dst).write_bytes(out.encode('utf-8'))
    print(f'literal {len(text[a:b].encode())} B -> {len(packed) + len(call) + 4} B')


if __name__ == '__main__':
    main()
