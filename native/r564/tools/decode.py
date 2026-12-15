"""Decode refs[78] (story graph) and ctx.geo from a readback MapleInit001.lua into JSON."""
import sys, json, re
from pathlib import Path
sys.path.insert(0, 'C:/Users/tacky/Documents/genshin/outputs/lua-limit-break-20261026-r1/work/python')
from lupa.lua53 import LuaRuntime
rb = Path(sys.argv[1]); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
lua = LuaRuntime(unpack_returned_tuples=True, encoding=None)
lua.execute(b'function __run(code,ctx) assert(load(code,"codec","t",_ENV))()(ctx) end')
ctx = lua.eval('{}')
lua.globals().__run((rb/'MapleCodec.lua').read_bytes().replace(b'\r\n', b'\n'), ctx)
def py(v, depth=0):
    if lua.eval('type')(v) == b'table':
        keys = list(v.keys())
        if keys and all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys)+1)):
            return [py(v[i], depth+1) for i in range(1, len(keys)+1)]
        return {(k.decode() if isinstance(k, bytes) else str(k)): py(v[k], depth+1) for k in keys}
    return v.decode('utf-8') if isinstance(v, bytes) else v
src = (rb/'MapleInit001.lua').read_bytes().replace(b'\r\n', b'\n').split(b'\n')
for line in src:
    m = re.match(rb'^refs\[78\]=readTable\("(.*)"\)$', line)
    if m:
        json.dump(py(ctx.readTable(m.group(1))), open(out/'graph.json', 'w', encoding='utf-8'), ensure_ascii=False)
    m = re.match(rb'^for k,v in pairs\(readTable\("(.*)"\)\)(.*)$', line)
    if m:
        print('geo tail:', m.group(2)[:200])
        json.dump(py(ctx.readTable(m.group(1))), open(out/'geo.json', 'w', encoding='utf-8'), ensure_ascii=False)
