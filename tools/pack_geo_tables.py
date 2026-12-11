"""Pack the atlas tables (ctx.geo) of MapleInit001-006 into one readTable string.

The atlas regions are plain Lua table literals with Japanese place names, about 770 KB of
script text. The stage editor counts script bytes against its 20 MiB stage-save limit, so they
are stored instead as one deflated table that MapleCodec's readTable expands at boot. The
values are unchanged: the tool decodes the packed string with the shipped MapleCodec and
compares every region with the literal it replaces (keys, values, string bytes and the Lua
integer/float subtype).

usage: pack_geo_tables.py <MapleCodec.lua> <in-dir> <out-dir>
Reads MapleInit001.lua..MapleInit006.lua from <in-dir>, writes the packed versions to <out-dir>.
"""
import re
import sys
import zlib
from pathlib import Path

from lupa.lua53 import LuaRuntime

FILES = [f'MapleInit00{i}.lua' for i in range(1, 7)]
GEO = re.compile(r'^ctx\.geo\[(\d+)\]=\{.*\}$')
# Same alphabet as MapleCodec's digit91: printable ASCII without quotes, dot and backslash.
ALPHABET = bytes(i for i in range(32, 127) if i not in (34, 39, 46, 92))


def pack_variable(stream):
    """The '?' text form read by MapleCodec readerVariable (basE91 with 13/14-bit words)."""
    output = bytearray(b'?')
    word = bits = 0
    for c in stream:
        word |= c << bits
        bits += 8
        if bits >= 14:
            value = word & 8191
            width = 13 if value >= 89 else 14
            value = word & ((1 << width) - 1)
            output += bytes((ALPHABET[value % 91], ALPHABET[value // 91]))
            word >>= width
            bits -= width
    if bits:
        output += bytes((ALPHABET[word % 91], ALPHABET[word // 91]))
    return output.decode('ascii')


def var(n):
    out = bytearray()
    while n >= 128:
        out.append(128 + (n & 127))
        n >>= 7
    out.append(n)
    return out


class Encoder:
    """Writes the tags MapleCodec readTable parses: 0-3 scalars, 5 numbers, 6/7 tables, 8/9 strings."""

    def __init__(self, lua):
        self.lua = lua
        mtype, ltype = lua.eval('math.type'), lua.eval('type')
        self.mtype = lambda x: (mtype(x) or b'').decode()
        self.ltype = lambda x: ltype(x).decode()
        self.fmt = lua.eval("function(x) local s=string.format('%.17g',x) if tonumber(s)~=x then error('float') end "
                            "if not s:find('[.eEn]') then s=s..'.0' end return s end")
        self.out = bytearray()
        self.strings = {}

    def put(self, v):
        t = self.ltype(v)
        if v is None:
            self.out.append(0)
        elif t == 'boolean':
            self.out.append(2 if v else 1)
        elif t == 'number' and self.mtype(v) == 'integer':
            n = 2 * v if v >= 0 else 2 * (-v - 1) + 1
            self.out.append(3)
            self.out += var(n)
        elif t == 'number':
            s = self.fmt(v)
            self.out.append(5)
            self.out += var(len(s)) + s
        elif t == 'string':
            b = v if isinstance(v, bytes) else v.encode('utf-8')
            if b in self.strings:
                self.out.append(8)
                self.out += var(self.strings[b])
            else:
                self.strings[b] = len(self.strings) + 1
                self.out.append(9)
                self.out += var(len(b)) + b
        elif t == 'table':
            keys = list(v.keys())
            n = len(keys)
            if all(self.mtype(k) == 'integer' for k in keys) and sorted(keys) == list(range(1, n + 1)):
                self.out.append(6)
                self.out += var(n)
                for i in range(1, n + 1):
                    self.put(v[i])
            else:
                self.out.append(7)
                self.out += var(n)
                for k in sorted(keys, key=lambda k: (str(self.ltype(k)), str(k))):
                    self.put(k)
                    self.put(v[k])
        else:
            raise TypeError(t)


def main():
    codec, src, dst = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    dst.mkdir(parents=True, exist_ok=True)
    lua = LuaRuntime(unpack_returned_tuples=True, encoding=None)
    # Line endings are normalised to LF, as the stage builds do before installing a script.
    sources = {name: (src / name).read_bytes().decode('utf-8').replace('\r\n', '\n') for name in FILES}
    lines = []
    for name in FILES:
        for line in sources[name].split('\n'):
            if line.startswith('ctx.geo['):
                assert GEO.match(line), line[:60]
                lines.append((name, line))
    # Evaluate the literals exactly as the stage does.
    original = lua.eval('{geo={}}')
    lua.execute(b'function __geo(ctx,chunk) assert(load(chunk,"geo","t",{ctx=ctx}))() end')
    for _, line in lines:
        lua.globals().__geo(original, line.encode('utf-8'))
    enc = Encoder(lua)
    enc.put(original.geo)
    raw = bytes(enc.out)
    comp = zlib.compressobj(9, zlib.DEFLATED, -15, 9)
    stream = comp.compress(raw) + comp.flush()
    packed = pack_variable(stream)
    # Decode with the shipped codec and compare with the literals.
    ctx = lua.eval('{}')
    lua.execute(b'function __run(code,ctx) assert(load(code,"codec","t",_ENV))()(ctx) end')
    lua.globals().__run(codec.read_bytes(), ctx)
    decoded = ctx.readTable(packed.encode('ascii'))
    lua.execute(b'''function __same(a,b,path)
 if type(a)~=type(b) then error(path..': type') end
 if type(a)=='number' and (math.type(a)~=math.type(b) or a~=b) then error(path..': number') end
 if type(a)~='table' then if a~=b then error(path..': value') end return end
 for k,v in pairs(a) do __same(v,b[k],path..'.'..tostring(k)) end
 for k in pairs(b) do if a[k]==nil then error(path..'.'..tostring(k)..': extra') end end
end''')
    lua.globals().__same(original.geo, decoded, b'geo')
    first = True
    for name in FILES:
        out = []
        for line in sources[name].split('\n'):
            if line.startswith('ctx.geo['):
                if first:
                    out.append('for k,v in pairs(readTable("' + packed + '")) do ctx.geo[k]=v end')
                    first = False
                continue
            out.append(line)
        text = '\n'.join(out)
        (dst / name).write_bytes(text.encode('utf-8'))
    before = sum(len(l.encode()) + 1 for _, l in lines)
    print(f'geo regions {len(lines)}: literals {before} B -> packed {len(packed) + 60} B '
          f'(table {len(raw)} B, deflate {len(stream)} B)')


if __name__ == '__main__':
    main()
