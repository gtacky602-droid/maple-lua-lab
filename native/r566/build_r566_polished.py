"""Build MAPLE_R566_POLISHED.gil from live-verified MAPLE_R565_FROST_LAZY.gil.

Polishes remaining working titles and atlas Lv-range anomalies cleanly without
touching any non-script protobuf fields or protected archive code:
1. Strip working-title suffixes (（週ボス試作）, （仮配置）, （試作）, （仮構造）, （仮） on
   working-title nodes/quests/regionGates/atlas pins) while keeping genuine in-universe names.
2. Fix starter area Lv-range spikes caused by single endgame rematch bosses:
   - geo[28] 星落ちの谷: Lv.1-112 -> Lv.1-16 (rematch boss pin itself keeps Lv.112)
   - geo[45] アビディアの森: Lv.60-144 -> Lv.60-79 (rematch boss pin itself keeps Lv.144)
3. Preserve all R565 lazy per-page atlas decoding, Frostmoon 83-map child page + 0 overlaps,
   Tunigi desert-only, and save premature-ACK fix.
"""
import base64
import hashlib
import io
import json
import re
import runpy
import shutil
import sys
import zlib
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

C2 = Path(r'C:\Users\tacky\MapleRC1-QA-1214\check02')
R565 = Path(r'c:\Users\tacky\Documents\genshin\outputs\maple-native-r565-frost-lazy')
OUT = Path(r'c:\Users\tacky\Documents\genshin\outputs\maple-native-r566-polished')
OUT.mkdir(parents=True, exist_ok=True)

BASE_GIL = R565 / 'MAPLE_R565_FROST_LAZY.gil'
TARGET_GIL = OUT / 'MAPLE_R566_POLISHED.gil'

q = runpy.run_path(str(C2 / 'archive-quarantine-0220.py'))
base_blob = BASE_GIL.read_bytes()
assert q['sha'](base_blob) == '9dc3bb1094a078cde4d122ce0678b7690cfc1df09f29bc6f5c6b7eb524239bfa'
_, scripts, _ = q['parse'](base_blob)

sys.path.insert(0, str(Path.home() / 'Documents/genshin/outputs/lua-limit-break-20261026-r1/work/python'))
from lupa.lua53 import LuaRuntime, lua_type

L = LuaRuntime(encoding=None)
codec = scripts[1073741827].splitlines()
setup = b'\n'.join(codec[:220] + codec[683:765])
decode = L.execute(setup + b'\nreturn function(x) return readTable(x) end')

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

CLEAN_PAIRS = [
    ('（週ボス試作）', ''),
    ('（仮配置）', ''),
    ('（試作）', ''),
    ('（仮構造）', ''),
    ('月映りの庭（仮）', '月映りの庭'),
    ('花翼の集付近の港（仮）', '花翼の集付近の港'),
    ('ナド・クライ特別地域（仮）', '霜月・特別地域'),
]

def clean_str_bytes(b: bytes) -> bytes:
    s = b.decode('utf-8')
    for old, new in CLEAN_PAIRS:
        s = s.replace(old, new)
    return s.encode('utf-8')

new_scripts = {}

# 1. MapleInit001 (1073741875): clean working titles on refs[78] nodes & quests right after reroute()
s1875 = scripts[1073741875]
polish_lua = """ do
  local function clean(s)
   if type(s)~='string' then return s end
   s=s:gsub('（週ボス試作）',''):gsub('（仮配置）',''):gsub('（試作）',''):gsub('（仮構造）','')
   s=s:gsub('月映りの庭（仮）','月映りの庭'):gsub('花翼の集付近の港（仮）','花翼の集付近の港')
   s=s:gsub('ナド・クライ特別地域（仮）','霜月・特別地域')
   return s
  end
  for _,n in ipairs(refs[78].nodes) do
   n.name=clean(n.name);n.region=clean(n.region)
  end
  for _,q in ipairs(refs[78].quests) do
   q.name=clean(q.name)
  end
 end
""".encode('utf-8')
anchor_1875 = b' local log=reroute(refs[78]);assert(#log==12)\nend\nend'
assert s1875.count(anchor_1875) == 1, 'Anchor not found in 1073741875'
new_scripts[1073741875] = s1875.replace(
    anchor_1875,
    b' local log=reroute(refs[78]);assert(#log==12)\nend\n' + polish_lua + b'end',
    1,
)

# 2. Clean atlas pages in MapleInit004..007 (1073741878..1073741881):
#    - clean working-title pin names on affected pages
#    - fix geo[28] (星落ちの谷) hi=16, geo[45] (アビディアの森) hi=79, and matching nation area entries
LV_HI_FIXES = {28: 16, 45: 79}
pages_updated = 0
for sid in (1073741878, 1073741879, 1073741880, 1073741881):
    body = scripts[sid]
    def repl(m):
        global pages_updated
        k = int(m.group(1))
        code = m.group(2)
        page = decode(code)
        changed = False
        if k in LV_HI_FIXES and page[b'hi'] != LV_HI_FIXES[k]:
            page[b'hi'] = LV_HI_FIXES[k]
            changed = True
        if page[b'areas']:
            for i in range(1, len(page[b'areas']) + 1):
                a = page[b'areas'][i]
                target_idx = int(a[2])
                if target_idx in LV_HI_FIXES and a[6] != LV_HI_FIXES[target_idx]:
                    a[6] = LV_HI_FIXES[target_idx]
                    changed = True
        if page[b'pins']:
            for i in range(1, len(page[b'pins']) + 1):
                p = page[b'pins'][i]
                orig = p[3]
                cleaned = clean_str_bytes(orig)
                if cleaned != orig:
                    p[3] = cleaned
                    changed = True
        if not changed:
            return m.group(0)
        new_code = pack_payload(ser_node(page))
        # Round-trip check
        assert ser_node(decode(new_code)) == ser_node(page)
        pages_updated += 1
        return f'ctx.geoRaw[{k}]="'.encode() + new_code + b'"'

    updated_body = re.sub(rb'ctx\.geoRaw\[(\d+)\]="([^"]+)"', repl, body)
    if updated_body != body:
        new_scripts[sid] = updated_body

print(f'Updated {pages_updated} lazy atlas pages (clean pin names + Starfell/Avidya Lv-range fixes).')

# 3. Clean working titles in MapleView (1073741882) regionGates line ONLY (protected archive untouched)
s1882 = scripts[1073741882]
lines_1882 = s1882.splitlines(keepends=True)
rg_hits = [i for i, l in enumerate(lines_1882) if l.startswith(b'local regionGates=')]
assert len(rg_hits) == 1
idx_rg = rg_hits[0]
cleaned_rg = clean_str_bytes(lines_1882[idx_rg])
if cleaned_rg != lines_1882[idx_rg]:
    lines_1882[idx_rg] = cleaned_rg
    new_scripts[1073741882] = b''.join(lines_1882)
    print('Cleaned working titles in MapleView regionGates.')

# Patch GIL byte-precisely
out_blob = base_blob
for sid, body in new_scripts.items():
    out_blob = q['edit'](out_blob, 50, lambda v, _sid=sid, _body=body: q['editscript'](v, _sid, lambda _: _body))

# Integrity checks
top_before, _, meta_before = q['parse'](base_blob)
top_after, after_scripts, meta_after = q['parse'](out_blob)
assert meta_before == meta_after
assert [(f, t, raw) for f, t, _, raw in top_before if f != 50] == [(f, t, raw) for f, t, _, raw in top_after if f != 50]
assert q['protected'](scripts[1073741882]) == q['protected'](after_scripts[1073741882])
max_sz, max_sid = max((len(b), sid) for sid, b in after_scripts.items())
assert max_sz < 459148

TARGET_GIL.write_bytes(out_blob)
out_sha = q['sha'](out_blob)
print(f'Wrote {TARGET_GIL} ({len(out_blob)} B, sha256={out_sha}, max_script={max_sz} B)')

# Copy to Beyond_Local_Export safely (no overwrite)
ble_dst = Path(r'C:\Users\tacky\AppData\LocalLow\miHoYo\Genshin Impact\BeyondLocal\Beyond_Local_Export\MAPLE_R566_POLISHED.gil')
if ble_dst.exists():
    assert q['sha'](ble_dst.read_bytes()) == out_sha, 'Existing Beyond_Local_Export file differs!'
else:
    shutil.copy2(TARGET_GIL, ble_dst)
    assert q['sha'](ble_dst.read_bytes()) == out_sha
print('Delivered safely to Beyond_Local_Export:', ble_dst)

# Extract readback for headless verification & regressions
id_to_name = json.loads((R565 / 'script_id_map.json').read_text(encoding='utf-8'))
(OUT / 'script_id_map.json').write_text(json.dumps(id_to_name, indent=2), encoding='utf-8')
rb = OUT / 'work' / 'MAPLE_R566_POLISHED' / 'work' / 'readback'
rb.mkdir(parents=True, exist_ok=True)
for sid, body in after_scripts.items():
    (rb / id_to_name[str(sid)]).write_bytes(body)

manifest = {
    'stage': 'MAPLE_R566_POLISHED',
    'base_gil': str(BASE_GIL),
    'base_sha256': q['sha'](base_blob),
    'output_gil': str(TARGET_GIL),
    'output_sha256': out_sha,
    'bytes': len(out_blob),
    'max_script_bytes': max_sz,
    'max_script_id': max_sid,
    'pages_updated': pages_updated,
    'non_script_fields_byte_identical': True,
    'archive_protected_unchanged': True,
}
(OUT / 'MAPLE_R566_POLISHED-build.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
