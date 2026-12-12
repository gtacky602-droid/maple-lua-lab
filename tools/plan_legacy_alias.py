"""Plan for dropping the legacy (high-resolution) grids of the MapleArt scripts (R550 on).

Most MapleArt entries carry three grids: legacy (the oldest and largest), h48c32 and h32c16. The
native view draws battle sprites from h64c32/h48c32/h32c16 and reads legacy only for its size
(profiles.legacy.width/height) and for the art gallery's high-resolution page. A legacy grid that no
entry uses as h48c32 or h32c16 can therefore be replaced by an alias record

    profiles[L]={width,height,"=",T}

which keeps the legacy size and draws the entry's own h48c32 grid T scaled to it (MapleCodec decodes
"=" records, see native/r550-legacy-alias.mjs). Some h48c32/h32c16 grids are stored as a variant or
a motion patch of the legacy grid (MapleCodec variantBytes/motionBytes take profiles[p[6]] as the
donor). Those are re-encoded on their own, as independent pixels (p[5]=-2, the filter mode with the
shortest text) or plain, and checked to decode to the same runs with the shipped MapleCodec.

usage: plan_legacy_alias.py <readback dir> <plan.json>
The readback dir holds the stage's scripts (MapleCodec.lua, MapleArt*.lua).
"""
import json
import re
import sys
import zlib
from pathlib import Path

from lupa.lua53 import LuaRuntime

ALPHABET91 = ''.join(chr(32 + i) for i in range(95) if chr(32 + i) not in '"\'.\\')
assert len(ALPHABET91) == 91
RECORD = re.compile(r'\nprofiles\[(-?\d+)\]=\{(.*?)\}(?=\n)')


def variable_bytes(data):
    """MapleCodec readerVariable ('?' form), as native/weekly-pose-sheet.mjs variableBytes."""
    out, word, bits = ['?'], 0, 0
    for c in data:
        word |= c << bits
        bits += 8
        if bits >= 14:
            width = 13 if (word & 8191) >= 89 else 14
            value = word & ((1 << width) - 1)
            out.append(ALPHABET91[value % 91] + ALPHABET91[value // 91])
            word >>= width
            bits -= width
    if bits > 0:
        out.append(ALPHABET91[word % 91] + ALPHABET91[word // 91])
    return ''.join(out)


def deflate(data):
    comp = zlib.compressobj(9, zlib.DEFLATED, -15, 9)
    return comp.compress(data) + comp.flush()


def filtered(plane, width, mode):
    """Inverse of MapleCodec independentPixels for p[5]=-2 and the given p[6] mode."""
    out = bytearray(plane)
    vertical = mode in (1, 4)
    stride = width if vertical else 1
    for i in range(stride, len(plane)):
        if vertical or i % width:
            out[i] = plane[i] ^ plane[i - stride] if mode < 3 else (plane[i] - plane[i - stride]) & 255
    return bytes(out)


def planar(width, height, runs):
    keys = sorted({r[4] for r in runs})
    assert 0 < len(keys) <= 255
    index = {k: i + 1 for i, k in enumerate(keys)}
    plane = bytearray(width * height)
    for x, y, w, h, c in runs:
        for yy in range(y, y + h):
            plane[yy * width + x:yy * width + x + w] = bytes([index[c]]) * w
    return keys, bytes(plane)


def encode(width, height, keys, plane):
    """Shortest independent record: plain, or p[5]=-2 with a filter mode."""
    palette = b''.join(bytes.fromhex(k[1:]) for k in keys)
    best = None
    for mode in (None, 0, 1, 4, 5):
        body = plane if mode is None else filtered(plane, width, mode)
        text = variable_bytes(deflate(palette + body))
        record = f'{{{width},{height},{len(keys)},"{text}"' + ('}' if mode is None else f',-2,{mode}}}')
        if best is None or len(record) < len(best):
            best = record
    return best


def encode_variant(width, height, keys, plane, base_id, bw, bh, bkeys, bplane):
    """Shortest MapleCodec variantBytes record against an independent base grid (p[9] unset):
    a table from the base's colour index to a predicted index, then the XOR (p[8]=0) or the
    difference (p[8]=1) of the actual index, deflated with the palette."""
    palette = b''.join(bytes.fromhex(k[1:]) for k in keys)
    bc = len(bkeys)
    best = None
    for align in (0, 1):
        columns = [((2 * x + align) * bw) // (2 * width) for x in range(width)]
        rows = [((2 * y + align) * bh) // (2 * height) for y in range(height)]
        donor = bytes(bplane[rows[y] * bw + columns[x]] for y in range(height) for x in range(width))
        counts = [dict() for _ in range(bc + 1)]
        for d, t in zip(donor, plane):
            counts[d][t] = counts[d].get(t, 0) + 1
        table = bytes(max(c, key=lambda t: (c[t], -t)) if c else 0 for c in counts)
        for mode in (0, 1):
            residual = bytes((t ^ table[d]) if mode == 0 else (t - table[d]) & 255 for d, t in zip(donor, plane))
            text = variable_bytes(deflate(palette + table + residual))
            record = f'{{{width},{height},{len(keys)},"{text}",0,{base_id},{align},{mode}}}'
            if best is None or len(record) < len(best):
                best = record
    return best


def fields(body):
    """Numbers before and after the data string of a record body."""
    parts = re.split(r'"[^"]*"', body)
    head = [x for x in parts[0].split(',') if x.strip()]
    tail = [x for x in parts[-1].split(',') if x.strip()] if len(parts) > 1 else []
    return head, tail


def load(lua, readback):
    lua.execute(b'function __run(code,name,ctx) assert(load(code,name,"t",_ENV))()(ctx) end')
    ctx = lua.eval('{}')
    lua.globals().__run((readback / 'MapleCodec.lua').read_bytes(), b'MapleCodec', ctx)
    lua.execute(b'''function __wrap(ctx)
     local make=ctx.makeArt;__maps={}
     ctx.makeArt=function(meta,ids) __maps[#__maps+1]=ids return make(meta,ids) end
    end
    function __runs(ctx,id)
     local p=ctx.profile(id);local t={p.width,p.height}
     for _,r in ipairs(p.runs) do for k=1,5 do t[#t+1]=r[k] end end
     return table.concat(t,',')
    end''')
    lua.globals().__wrap(ctx)
    return ctx


def runs_of(lua, ctx, pid):
    s = lua.globals().__runs(ctx, pid).decode().split(',')
    runs = [[int(s[k]), int(s[k + 1]), int(s[k + 2]), int(s[k + 3]), s[k + 4]] for k in range(2, len(s), 5)]
    return int(s[0]), int(s[1]), runs


def main():
    readback, out = Path(sys.argv[1]), Path(sys.argv[2])
    arts = sorted(readback.glob('MapleArt*.lua'))
    records = {}
    for path in arts:
        for m in RECORD.finditer(path.read_text(encoding='utf-8')):
            records[int(m.group(1))] = (path.stem, m.group(2))
    lua = LuaRuntime(unpack_returned_tuples=True, encoding=None)
    ctx = load(lua, readback)
    for path in arts:
        lua.globals().__run(path.read_bytes(), path.stem.encode(), ctx)
    maps = [dict(m.items()) for m in lua.globals().__maps.values()]
    maps = [{k.decode(): v for k, v in m.items()} for m in maps]
    graded = {v for m in maps for k, v in m.items() if k != 'legacy'}
    target = {}
    for m in maps:
        legacy = m.get('legacy')
        # Entries replaced later (MapleInit005 points art[775] etc. at a redrawn pose) may name
        # records that earlier builds already removed.
        if legacy is None or legacy in graded or legacy not in records:
            continue
        target.setdefault(legacy, set()).add(m['h48c32'])
    aliases = {}
    for legacy, ts in sorted(target.items()):
        head, _ = fields(records[legacy][1])
        t = min(ts)
        aliases[legacy] = {'script': records[legacy][0], 'width': int(head[0]), 'height': int(head[1]), 'target': t}
    # Grids predicted from a dropped legacy grid.
    dependents = {}
    for pid, (script, body) in records.items():
        head, tail = fields(body)
        # MapleCodec spriteBytes: p[5]==-2 independent, p[7] set: variant of profiles[p[6]],
        # p[5]==0: motion patch of profiles[p[6]], other p[5]: unpackPose (p[4] may name a group).
        assert not (len(head) == 4 and head[3].strip().lstrip('-').isdigit() and int(head[3]) in aliases), pid
        p5 = tail[0].strip() if tail else None
        donor = p5 != '-2' and (len(tail) >= 3 or p5 == '0')
        if donor and int(tail[1]) in aliases:
            dependents[pid] = script
    grids = {pid: runs_of(lua, ctx, pid) for pid in dependents}
    planes = {pid: planar(*g) for pid, g in grids.items()}
    # An h32c16 grid whose h48c32 sibling is re-encoded here may be a variant of that sibling.
    sibling = {m['h32c16']: m['h48c32'] for m in maps
               if m.get('h32c16') in dependents and m.get('h48c32') in dependents and m['h32c16'] != m['h48c32']}
    plan_dep = {}
    for pid, script in sorted(dependents.items()):
        w, h, _ = grids[pid]
        keys, plane = planes[pid]
        record = encode(w, h, keys, plane)
        if pid in sibling:
            b = sibling[pid]
            bw, bh, _ = grids[b]
            other = encode_variant(w, h, keys, plane, b, bw, bh, *planes[b])
            if len(other) < len(record):
                record = other
        plan_dep[pid] = {'script': script, 'record': record, 'before': len(records[pid][1]) + 2}
    # A variant's base is a sibling stored above as an independent record.
    for d in plan_dep.values():
        _, tail = fields(d['record'][1:-1])
        if len(tail) >= 3:
            assert len(fields(plan_dep[int(tail[1])]['record'][1:-1])[1]) < 3
    # Check: a fresh codec with only the new records decodes the same runs.
    check = LuaRuntime(unpack_returned_tuples=True, encoding=None)
    cctx = load(check, readback)
    for path in arts:
        check.globals().__run(path.read_bytes(), path.stem.encode(), cctx)
    for pid in aliases:
        cctx.profiles[pid] = None
    for pid, d in plan_dep.items():
        check.execute(f'__new=({d["record"]})'.encode())
        cctx.profiles[pid] = check.eval('__new')
    for pid in plan_dep:
        assert runs_of(check, cctx, pid) == grids[pid], pid
    plan = {'aliases': {str(k): v for k, v in aliases.items()},
            'dependents': {str(k): v for k, v in plan_dep.items()},
            'aliasTargets': {str(k): sorted(v) for k, v in target.items() if len(v) > 1}}
    out.write_text(json.dumps(plan, indent=1) + '\n', encoding='utf-8')
    dropped = sum(len(records[k][1]) for k in aliases)
    print(f'aliases {len(aliases)} ({dropped} B of records), dependents {len(plan_dep)} '
          f'({sum(d["before"] for d in plan_dep.values())} B -> {sum(len(d["record"]) for d in plan_dep.values())} B)')


if __name__ == '__main__':
    main()
