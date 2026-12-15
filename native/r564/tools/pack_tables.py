"""Pack the patched story graph and the tiered atlas as MapleCodec readTable strings.

usage: pack_tables.py <readback dir> <graph-patched.json> <geo-tiers.json> <out dir>
The graph is patched in Lua on the decoded table (graph_patch.lua) and must equal the JSON the atlas was
built from. Both strings are decoded again with the shipped MapleCodec and compared value by value.
"""
import json
import re
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = Path(__file__).resolve().parents[3]
sys.path.insert(0, 'C:/Users/tacky/Documents/genshin/outputs/lua-limit-break-20261026-r1/work/python')
sys.path.insert(0, str(LAB / 'tools'))
from lupa.lua53 import LuaRuntime
from pack_geo_tables import Encoder, pack_variable
from pack_lua_literal import SAME

rb, graph_json, geo_json, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
out.mkdir(parents=True, exist_ok=True)
lua = LuaRuntime(unpack_returned_tuples=True, encoding=None)
lua.execute(b'function __run(code,ctx) assert(load(code,"codec","t",_ENV))()(ctx) end')
ctx = lua.eval('{}')
lua.globals().__run((rb / 'MapleCodec.lua').read_bytes().replace(b'\r\n', b'\n'), ctx)
lua.execute(SAME)
ltype = lua.eval('type')


def py(v):
    if ltype(v) == b'table':
        keys = list(v.keys())
        if keys and all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
            return [py(v[i]) for i in range(1, len(keys) + 1)]
        return {(k.decode() if isinstance(k, bytes) else str(k)): py(v[k]) for k in keys}
    return v.decode('utf-8') if isinstance(v, bytes) else v


def to_lua(v, int_keys=False):
    if isinstance(v, dict):
        t = lua.eval('{}')
        for k, x in v.items():
            t[int(k) if int_keys else k.encode('utf-8')] = to_lua(x)
        return t
    if isinstance(v, list):
        t = lua.eval('{}')
        for i, x in enumerate(v):
            t[i + 1] = to_lua(x)
        return t
    return v.encode('utf-8') if isinstance(v, str) else v


def pack(value):
    enc = Encoder(lua)
    enc.put(value)
    comp = zlib.compressobj(9, zlib.DEFLATED, -15, 9)
    packed = pack_variable(comp.compress(bytes(enc.out)) + comp.flush())
    lua.globals().__same(value, ctx.readTable(packed.encode('ascii')), b'value')
    return packed


source = (rb / 'MapleInit001.lua').read_bytes().replace(b'\r\n', b'\n').split(b'\n')
line = next(l for l in source if l.startswith(b'refs[78]=readTable("'))
graph = ctx.readTable(re.match(rb'^refs\[78\]=readTable\("(.*)"\)$', line).group(1))
before = py(graph)
log = lua.execute((HERE / 'graph_patch.lua').read_bytes())(graph)
log = [x.decode('utf-8') for x in log.values()]
after = py(graph)
assert after == json.load(open(graph_json, encoding='utf-8')), 'Lua patch and JSON patch differ'
changed_nodes = [a['id'] for a, b in zip(after['nodes'], before['nodes']) if a != b]
changed_quests = [a['id'] for a, b in zip(after['quests'], before['quests']) if a != b]
assert {k: v for k, v in after.items() if k not in ('nodes', 'quests')} == {k: v for k, v in before.items() if k not in ('nodes', 'quests')}
packed_graph = pack(graph)

geo = json.load(open(geo_json, encoding='utf-8'))
packed_geo = pack(to_lua(geo, int_keys=True))
(out / 'graph.txt').write_text(packed_graph, encoding='ascii')
(out / 'geo.txt').write_text(packed_geo, encoding='ascii')
report = {'graphLog': log, 'changedNodes': changed_nodes, 'changedQuests': changed_quests,
          'graphChars': len(packed_graph), 'geoChars': len(packed_geo), 'geoEntries': len(geo),
          'init001Before': sum(len(l) + 1 for l in source)}
(out / 'pack.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
print(json.dumps(report, ensure_ascii=False))
