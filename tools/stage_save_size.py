"""Estimate the editor's "stage save data size" (ステージセーブデータのサイズ, limit 20) of a .gil.

Test play refuses a stage whose value is over 20. The value is in MiB (2**20 bytes):

    value = (bytes of all client-script sources + non-script part) / 2**20

Calibration from two stages the editor reported:
  * MAPLE_R542 (2026-12-12): editor 20.0778. Script sources 17,361,515 B, 6,210 placed
    entities, so the non-script part is 3,691,584 B (+-52 B from the 4-digit rounding).
  * MAPLE_FULL_R3B (2026-11-24): editor 46.10134. One script of 46,761,227 B, 2,654 entities,
    non-script part 1,579,532 B.
With script bytes counted one to one, the non-script part of both is about 594 B per entity
(594.5 and 595.2), so script text is counted at its byte length and the rest is the entities.
R538 (19.6848 by this formula) passed test play.

For a stage whose non-script fields are byte-identical to R542's (R538 to R542 and stages built
from them that only change scripts), the result is exact to the editor's rounding. Otherwise the
non-script part is estimated as 594 B per entity plus 3.2 KB.

usage: stage_save_size.py <stage.gil> [...]
"""
import hashlib
import sys

R542_REST = '2a576a99f205'  # sha256 prefix of R542's non-script fields (all but 2 and 50)
R542_REST_BYTES = 3_691_584
PER_ENTITY, FIXED = 593.94, 3_214
LIMIT, MARGIN = 20.0, 19.80


def fields(b):
    p = 0
    out = []

    def varint():
        nonlocal p
        n = s = 0
        while True:
            v = b[p]
            p += 1
            n |= (v & 127) << s
            s += 7
            if v < 128:
                return n

    while p < len(b):
        start = p
        key = varint()
        fid, wire = key >> 3, key & 7
        data = None
        if wire == 0:
            varint()
        elif wire == 2:
            n = varint()
            data = b[p:p + n]
            p += n
        elif wire == 1:
            p += 8
        elif wire == 5:
            p += 4
        else:
            raise ValueError('unsupported wire type')
        out.append((fid, data, b[start:p]))
    return out


def measure(path):
    gil = open(path, 'rb').read()
    assert int.from_bytes(gil[16:20], 'big') == len(gil) - 24, 'not a stage container'
    top = fields(gil[20:-4])
    lua = scripts = 0
    for fid, data, _ in top:
        if fid == 50:
            for sid, entry, _ in fields(data):
                if sid == 1:
                    for k, source, _ in fields(entry):
                        if k == 5:
                            lua += len(source)
                            scripts += 1
    rest = hashlib.sha256(b''.join(raw for fid, _, raw in top if fid not in (2, 50))).hexdigest()[:12]
    entities = sum(1 for fid, data, _ in top if fid == 9 for e, _, _ in fields(data) if e == 502)
    exact = rest == R542_REST
    other = R542_REST_BYTES if exact else round(PER_ENTITY * entities + FIXED)
    value = (lua + other) / 2**20
    return dict(file=path, gilBytes=len(gil), scripts=scripts, scriptBytes=lua, entities=entities,
                nonScriptBytes=other, exact=exact, value=round(value, 4),
                roomTo1980=int(MARGIN * 2**20) - lua - other)


def main():
    for path in sys.argv[1:]:
        r = measure(path)
        flag = 'over 20' if r['value'] > LIMIT else 'over 19.80' if r['value'] > MARGIN else 'ok'
        print(f"{r['value']:.4f} {'exact' if r['exact'] else 'estimate'} {flag}: scripts {r['scriptBytes']:,} B,"
              f" non-script {r['nonScriptBytes']:,} B, entities {r['entities']}, room to 19.80 {r['roomTo1980']:,} B  {path}")


if __name__ == '__main__':
    main()
