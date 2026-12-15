"""Build MAPLE_R565_FROST_LAZY.gil from HOLD-BD-SAVE-PREMATURE-1900-NO-IMPORT.gil.

Changes (strictly isolated, never overwrites existing GIL):
1. MapleInit001 (1073741875): add Tunigi desert-only exit removal (drop sumeru-field <-> tunigi-camp).
2. geo[24] (霜月): recompute non-overlapping tag positions accounting for g.child at slot 1 of page 0.
3. MapleInit004..007 (1073741878..1073741881) + MapleView (1073741882):
   replace eager 383 KB all-83-pages atlas decode with lazy per-page decode + lightweight ctx.geoMeta.
"""
import base64
import hashlib
import io
import json
import runpy
import sys
import zlib
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

C2 = Path(r'C:\Users\tacky\MapleRC1-QA-1214\check02')
OUT = Path(r'c:\Users\tacky\Documents\genshin\outputs\maple-native-r565-frost-lazy')
BASE_GIL = C2 / 'hold-save-premature-1900' / 'HOLD-BD-SAVE-PREMATURE-1900-NO-IMPORT.gil'
TARGET_GIL = OUT / 'MAPLE_R565_FROST_LAZY.gil'

q = runpy.run_path(str(C2 / 'archive-quarantine-0220.py'))
base_blob = BASE_GIL.read_bytes()
assert q['sha'](base_blob) == '358f3dfe6a183c758b549cfb39510c2f75b1fadf9b12a70aae5fe2595b3a96d5', 'Unexpected base GIL hash'

_, scripts, base_meta = q['parse'](base_blob)

# 1. Load Lua 5.3 codec from the GIL itself
sys.path.insert(0, str(Path.home() / 'Documents/genshin/outputs/lua-limit-break-20261026-r1/work/python'))
from lupa.lua53 import LuaRuntime, lua_type

L = LuaRuntime(encoding=None)
codec = scripts[1073741827].splitlines()
setup = b'\n'.join(codec[:220] + codec[683:765])
decode = L.execute(setup + b'\nreturn function(x) local t=os.clock();local r=readTable(x);return r,(os.clock()-t)*1000 end')

row_1880 = next(l for l in scripts[1073741880].splitlines() if b'ctx.geo[k]=v' in l)
lit = row_1880.split(b'pairs(readTable(', 1)[1].split(b')) do v.index', 1)[0]
eager = lit[1:-1]
geo, eager_ms = decode(eager)
print(f'Decoded eager 83-page atlas: {len(eager)} B in {eager_ms:.1f} ms')

# Serializer matching Lua readTable binary format
def enc_vint(n: int) -> bytearray:
    out = bytearray()
    while n > 127:
        out.append(128 + n % 128)
        n //= 128
    out.append(n)
    return out

def ser_node(t) -> bytes:
    if t is None:
        return b'\0'
    if type(t) is bool:
        return b'\2' if t else b'\1'
    if type(t) is int:
        return b'\3' + bytes(enc_vint(2 * t if t >= 0 else -2 * t - 1))
    if isinstance(t, float):
        if t.is_integer():
            return ser_node(int(t))
        b = repr(t).encode()
        return b'\5' + bytes(enc_vint(len(b))) + b
    if isinstance(t, bytes):
        return b'\4' + bytes(enc_vint(len(t))) + t
    if isinstance(t, str):
        b = t.encode('utf-8')
        return b'\4' + bytes(enc_vint(len(b))) + b
    if isinstance(t, list):
        return b'\6' + bytes(enc_vint(len(t))) + b''.join(ser_node(x) for x in t)
    if isinstance(t, dict):
        items = sorted(t.items(), key=lambda kv: ser_node(kv[0]))
        return b'\7' + bytes(enc_vint(len(items))) + b''.join(ser_node(k) + ser_node(v) for k, v in items)
    assert lua_type(t) == 'table', type(t)
    o = sorted(t.items(), key=lambda kv: ser_node(kv[0]))
    if set(k for k, _ in o) == set(range(1, len(o) + 1)):
        return b'\6' + bytes(enc_vint(len(o))) + b''.join(ser_node(t[k]) for k in range(1, len(o) + 1))
    return b'\7' + bytes(enc_vint(len(o))) + b''.join(ser_node(k) + ser_node(u) for k, u in o)

def pack_payload(raw: bytes) -> bytes:
    z = zlib.compressobj(9, wbits=-15)
    code = b'~' + base64.b85encode(z.compress(raw) + z.flush(), pad=True)
    assert b'"' not in code and b'\\' not in code and b'\n' not in code
    return code

# 2. Fix tag overlaps on geo[24] (霜月) accounting for g.child occupying slot 1 of page 0
def fix_frostmoon_tags(g24):
    # Map grid (gx, gy) -> screen (sx, sy): sx = -580 + gx * 4.7, sy = 252 - gy * 4.45
    # Bounds for WorldPin: sx in [-540, 226] => gx in [8.52, 171.48]; sy in [-181, 240] => gy in [2.70, 97.30]
    # Non-overlap: abs(dx_screen) >= 96 or abs(dy_screen) >= 33 => abs(dgx) >= 20.5 or abs(dgy) >= 7.5
    pins = [g24[b'pins'][i] for i in range(1, len(g24[b'pins']) + 1)]
    warp_pins = [p for p in pins if p[8] and p[8] != b'']
    # Build pages exactly as atlasUi.list does: slot 0 is child, then warp_pins
    slots = [None] + warp_pins
    per = 7 if len(slots) > 8 else 8
    fixed_count = 0
    for start in range(0, len(slots), per):
        page_pins = [p for p in slots[start:start + per] if p is not None]
        placed = []
        for p in page_pins:
            px, py = float(p[1]), float(p[2])
            at = p[9]
            cur_x = float(at[1]) if at else px
            cur_y = float(at[2]) if at else py - 5.5

            def ok(gx, gy):
                sx, sy = -580.0 + gx * 4.7, 252.0 - gy * 4.45
                if not (-540.0 <= sx <= 226.0 and -181.0 <= sy <= 240.0):
                    return False
                for ox, oy in placed:
                    osx, osy = -580.0 + ox * 4.7, 252.0 - oy * 4.45
                    if abs(sx - osx) < 96.5 and abs(sy - osy) < 33.5:
                        return False
                return True

            if ok(cur_x, cur_y):
                placed.append((cur_x, cur_y))
                continue

            # Search nearby candidate offsets in expanding rings around (px, py)
            best = None
            for dy in (0, -8, 8, -16, 16, -24, 24, -32, 32):
                for dx in (0, 22, -22, 44, -44, 66, -66):
                    cx, cy = round(px + dx, 1), round(py + dy, 1)
                    if ok(cx, cy):
                        dist = dx * dx + (dy * 2.2) ** 2
                        if best is None or dist < best[0]:
                            best = (dist, cx, cy)
            if best is None:
                # Wider fallback grid search
                for gy in range(8, 94, 8):
                    for gx in range(14, 168, 22):
                        if ok(float(gx), float(gy)):
                            dist = (gx - px) ** 2 + ((gy - py) * 2.2) ** 2
                            if best is None or dist < best[0]:
                                best = (dist, float(gx), float(gy))
            assert best is not None, f'Could not place tag for pin {p[3]}'
            _, nx, ny = best
            if at is None:
                p[9] = L.table_from([nx, ny])
            else:
                at[1] = nx
                at[2] = ny
            placed.append((nx, ny))
            fixed_count += 1
    print(f'Fixed {fixed_count} overlapping tag positions on geo[24] (霜月).')

fix_frostmoon_tags(geo[24])

# 3. Encode each of the 83 pages independently + build lightweight geoMeta
page_blocks = {}
geo_meta = {}
for k in sorted(geo.keys()):
    page = geo[k]
    raw = ser_node(page)
    code = pack_payload(raw)
    # Round-trip verify
    rt, _ = decode(code)
    assert ser_node(rt) == raw, f'Roundtrip mismatch on page {k}'
    page_blocks[k] = code

    pins = page[b'pins']
    ids = [pins[i][4] for i in range(1, len(pins) + 1)] if pins else []
    geo_meta[k] = {
        b't': int(page[b'tier']) if page[b'tier'] is not None else 0,
        b'p': int(page[b'parent']) if page[b'parent'] is not None else 0,
        b'ids': ids,
    }

meta_raw = ser_node(geo_meta)
meta_code = pack_payload(meta_raw)
rt_meta, meta_ms = decode(meta_code)
assert ser_node(rt_meta) == meta_raw
print(f'Built ctx.geoMeta: {len(meta_code)} B compressed (decode {meta_ms:.2f} ms)')

# 4. Distribute 83 page blocks across MapleInit004..007 (1073741878..1073741881)
init_ids = (1073741878, 1073741879, 1073741880, 1073741881)
base_sizes = {sid: len(scripts[sid]) for sid in init_ids}
base_sizes[1073741880] -= len(row_1880) + 1
buckets = {sid: [] for sid in init_ids}
for k, code in sorted(page_blocks.items(), key=lambda kv: (-len(kv[1]), kv[0])):
    sid = min(base_sizes, key=base_sizes.get)
    buckets[sid].append((k, code))
    base_sizes[sid] += len(code) + 20

# Helper to insert lines right before the final `end` of an init script
def append_before_final_end(script_bytes: bytes, addition: bytes) -> bytes:
    stripped = script_bytes.rstrip(b'\r\n')
    assert stripped.endswith(b'\nend'), 'Expected script to end with \\nend'
    return stripped[:-4] + b'\n' + addition + b'\nend\n'

# Prepare modified scripts
new_scripts = {}

# (A) MapleInit001 (1073741875): add Tunigi desert-only exit drop
s1875 = scripts[1073741875]
anchor_tunigi = b" add('mond-wp-8',{to='anemo-approach',x=760,arrivalX=60,arrivalY=480,rideLabel='\xe5\xb2\xa9\xe6\xa3\x9a\xe3\x81\xae\xe5\xa5\xa5\xe3\x81\x8b\xe3\x82\x89\xe7\x84\xa1\xe7\x9b\xb8\xe3\x81\xae\xe9\xa2\xa8\xe3\x81\xb8'})\n"
assert s1875.count(anchor_tunigi) == 1, 'Tunigi anchor not found in 1073741875'
assert s1875.count(b'local log=reroute(refs[78]);assert(#log==10)') == 1, 'log==10 anchor not found in 1073741875'
s1875_new = s1875.replace(
    anchor_tunigi,
    anchor_tunigi + b" drop('sumeru-field','tunigi-camp')\n drop('tunigi-camp','sumeru-field')\n",
    1,
).replace(
    b'local log=reroute(refs[78]);assert(#log==10)',
    b'local log=reroute(refs[78]);assert(#log==12)',
    1,
)
new_scripts[1073741875] = s1875_new

# (B) MapleInit004, 005, 007: register their assigned ctx.geoRaw[k] blocks
for sid in (1073741878, 1073741879, 1073741881):
    lines = [b'ctx.geoRaw=ctx.geoRaw or {}']
    for k, code in sorted(buckets[sid]):
        lines.append(f'ctx.geoRaw[{k}]="'.encode() + code + b'"')
    new_scripts[sid] = append_before_final_end(scripts[sid], b'\n'.join(lines))

# (C) MapleInit006 (1073741880): replace eager row_1880 with lazy loader + ctx.geoMeta + assigned ctx.geoRaw blocks
s1880 = scripts[1073741880]
assert s1880.count(row_1880) == 1
lazy_lines = [
    b'ctx.geoRaw=ctx.geoRaw or {}',
    b'ctx.geoMeta=readTable("' + meta_code + b'")',
]
for k, code in sorted(buckets[1073741880]):
    lazy_lines.append(f'ctx.geoRaw[{k}]="'.encode() + code + b'"')
lazy_lines.append(
    b'setmetatable(ctx.geo,{__index=function(t,k) '
    b'local raw=ctx.geoRaw and ctx.geoRaw[k];if not raw then return nil end;'
    b'local v=readTable(raw);v.index=k;rawset(t,k,v);ctx.geoRaw[k]=nil;return v end})'
)
new_scripts[1073741880] = s1880.replace(row_1880, b'\n'.join(lazy_lines), 1)

# (D) MapleView (1073741882): update atlasUi.visits and atlasUi.here to use ctx.geoMeta (no eager page decodes!)
s1882 = scripts[1073741882]
old_visits_here = (
    b"function atlasUi.visits(index)\n"
    b" local seen,total=0,0\n"
    b" local visited=s.story and s.story.visited or {}\n"
    b" for _,p in ipairs(ctx.geo[index].pins) do\n"
    b"  total=total+1\n"
    b"  if visited[p[4]] then seen=seen+1 end\n"
    b" end\n"
    b" return seen,total\n"
    b"end\n"
    b"function atlasUi.here()\n"
    b" if not atlasUi.where then\n"
    b"  atlasUi.where={}\n"
    b"  for index,g in pairs(ctx.geo) do\n"
    b"   if g.tier==2 then for _,p in ipairs(g.pins) do atlasUi.where[p[4]]={g.parent,index} end end\n"
    b"  end\n"
    b" end\n"
    b" return atlasUi.where[s.story and s.story.node or ''] or {}\n"
    b"end"
)
new_visits_here = (
    b"function atlasUi.visits(index)\n"
    b" local seen,total=0,0\n"
    b" local visited=s.story and s.story.visited or {}\n"
    b" local m=ctx.geoMeta and ctx.geoMeta[index]\n"
    b" if m then\n"
    b"  for _,id in ipairs(m.ids) do total=total+1;if visited[id] then seen=seen+1 end end\n"
    b"  return seen,total\n"
    b" end\n"
    b" for _,p in ipairs(ctx.geo[index].pins) do\n"
    b"  total=total+1\n"
    b"  if visited[p[4]] then seen=seen+1 end\n"
    b" end\n"
    b" return seen,total\n"
    b"end\n"
    b"function atlasUi.here()\n"
    b" if not atlasUi.where then\n"
    b"  atlasUi.where={}\n"
    b"  if ctx.geoMeta then\n"
    b"   for index,m in pairs(ctx.geoMeta) do\n"
    b"    if m.t==2 then for _,id in ipairs(m.ids) do atlasUi.where[id]={m.p,index} end end\n"
    b"   end\n"
    b"  else\n"
    b"   for index,g in pairs(ctx.geo) do\n"
    b"    if g.tier==2 then for _,p in ipairs(g.pins) do atlasUi.where[p[4]]={g.parent,index} end end\n"
    b"   end\n"
    b"  end\n"
    b" end\n"
    b" return atlasUi.where[s.story and s.story.node or ''] or {}\n"
    b"end"
)
assert s1882.count(old_visits_here) == 1, 'atlasUi.visits/here anchor not found in 1073741882'
new_scripts[1073741882] = s1882.replace(old_visits_here, new_visits_here, 1)

# 5. Patch GIL byte-precisely
out_blob = base_blob
for sid, body in new_scripts.items():
    out_blob = q['edit'](out_blob, 50, lambda v, _sid=sid, _body=body: q['editscript'](v, _sid, lambda _: _body))

# Verify protobuf integrity & non-script byte identity
top_before, _, meta_before = q['parse'](base_blob)
top_after, after_scripts, meta_after = q['parse'](out_blob)
assert meta_before == meta_after, 'Script metadata changed!'
assert [(f, t, raw) for f, t, _, raw in top_before if f != 50] == [(f, t, raw) for f, t, _, raw in top_after if f != 50], 'Non-script fields changed!'
assert len(after_scripts) == 57

# Verify archive codec / protocol in MapleView was NOT touched vs base_blob
assert q['protected'](scripts[1073741882]) == q['protected'](after_scripts[1073741882]), 'Protected archive section changed!'

# Verify all script sizes well below 459,148 B
max_sz, max_sid = max((len(b), sid) for sid, b in after_scripts.items())
print(f'Max script size: {max_sz} B (script {max_sid}, limit 459,148 B, headroom {459148 - max_sz} B)')
assert max_sz < 459148
for sid in sorted(new_scripts):
    print(f'  Modified script {sid}: {len(scripts[sid]):>7} -> {len(after_scripts[sid]):>7} B')

TARGET_GIL.write_bytes(out_blob)
out_sha = q['sha'](out_blob)
print(f'Wrote {TARGET_GIL} ({len(out_blob)} B, sha256={out_sha})')

# Extract readback for headless verification
id_to_name = json.loads((OUT / 'script_id_map.json').read_text(encoding='utf-8'))
rb = OUT / 'work' / 'MAPLE_R565_FROST_LAZY' / 'work' / 'readback'
rb.mkdir(parents=True, exist_ok=True)
for sid, body in after_scripts.items():
    (rb / id_to_name[str(sid)]).write_bytes(body)

manifest = {
    'stage': 'MAPLE_R565_FROST_LAZY',
    'base_gil': str(BASE_GIL),
    'base_sha256': q['sha'](base_blob),
    'output_gil': str(TARGET_GIL),
    'output_sha256': out_sha,
    'bytes': len(out_blob),
    'scripts': 57,
    'modified_script_ids': sorted(new_scripts.keys()),
    'max_script_bytes': max_sz,
    'max_script_id': max_sid,
    'non_script_fields_byte_identical': True,
    'archive_protected_unchanged_from_base': True,
    'eager_atlas_bytes': len(eager),
    'meta_compressed_bytes': len(meta_code),
    'meta_decode_ms': round(meta_ms, 2),
    'durableSaveVerified': False,
}
(OUT / 'MAPLE_R565_FROST_LAZY-build.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
print('Build manifest saved.')
