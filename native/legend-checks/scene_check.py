"""Decode each stored legend scene in the packed stage and with main's assets/MapleCodec.lua.

usage: scene_check.py <stage> <lab>
For each scene in evidence/<stage>-build.json (stored=true) the packed stage's profile
(ctx.backgrounds["detail:"..file]) refined by ctx.refinedScenery at every tier 4096..4096+count must
give the same pixels as main's codec on the bundle record (tools/build_scenery_batch.decode).
"""
import hashlib, json, re, sys
from pathlib import Path
import numpy as np
from lupa.lua53 import LuaRuntime

ROOT = Path(__file__).resolve().parent
stage, lab = sys.argv[1], Path(sys.argv[2])
build = json.loads((ROOT / 'evidence' / f'{stage}-build.json').read_text(encoding='utf8'))
readback = ROOT / 'work' / stage / 'work' / 'readback'

def pixels_of(runs, tiers):
    img = np.zeros((288, 512, 3), np.uint8); out = {}
    for i in range(1, len(runs) + 1):
        x, y, w, h, c = (runs[i][j] for j in range(1, 6))
        if isinstance(c, bytes): c = c.decode()
        img[y:y+h, x:x+w] = list(bytes.fromhex(c[1:7]))
        if i in tiers: out[i] = hashlib.sha256(img.tobytes()).hexdigest()
    return out

# Packed stage: run MapleCodec and the art/late scripts that hold scenes.
vm = LuaRuntime(encoding=None)
vm.execute(b'function __run(code,name,ctx) assert(load(code,name,"t",_ENV))()(ctx) end')
ctx = vm.eval('{modules={},refs={}}')
boot = (readback / 'MapleBoot.lua').read_text(encoding='utf8')
queue = re.findall(r'"(Maple\w+)"', boot.splitlines()[0])
hosts = set(build['scenePlacement'])
for name in queue:
    if name == 'MapleCodec' or name.startswith('MapleArt') or name in hosts:
        if name.startswith('MapleLogic') or name.startswith('MapleInit'):
            # Only the appended scene lines of a late host (its modules need the whole stage).
            text = (readback / (name + '.lua')).read_text(encoding='utf8')
            lines = [l for l in text.split('\n') if l.startswith(('ctx.profiles[6', 'ctx.scenerySplits[', 'ctx.sceneryCounts[', 'ctx.backgrounds[', 'assert(ctx.profiles[6'))]
            vm.globals().__run(('return function(ctx)\n' + '\n'.join(lines) + '\nend').encode(), name.encode(), ctx)
        else:
            vm.globals().__run((readback / (name + '.lua')).read_bytes(), name.encode(), ctx)

main = (lab / 'assets/MapleCodec.lua').read_bytes()
bundles = {}
for f in (lab / 'assets').glob('*-native-backgrounds.lua'):
    for m in re.finditer(r'\["([^"]+)"\]=\{base=\{512,288,"treeBits","([^"]*)"\},details="([^"]*)",count=(\d+)\}', f.read_text(encoding='utf8')):
        bundles.setdefault(m.group(1), m.groups()[1:])
report = {}
for scene in build['scenes']:
    if not scene['stored'] or scene['file'] in report: continue
    file = scene['file']; base, details, count = bundles[file]; count = int(count)
    tiers = list(range(4096, 4096 + count + 1, 512))
    detail = ctx.backgrounds[(b'detail:' + file.encode())]
    assert detail == scene['id'], file
    packed = pixels_of(ctx.refinedScenery(file.encode(), ctx.profile(detail)).runs, tiers)
    m = LuaRuntime(encoding=None); mctx = m.table(); m.execute(main)(mctx)
    mctx[b'profiles'][1] = m.table_from([512, 288, b'treeBits', base.encode()])
    mctx[b'scenerySplits'][b'scene'] = details.encode()
    ref = pixels_of(mctx[b'refinedScenery'](b'scene', mctx[b'profile'](1))[b'runs'], tiers)
    low = ctx.backgrounds[file.encode()]
    report[file] = {'tiers': {str(k): v for k, v in packed.items()}, 'sameAsMain': packed == ref, 'lowTierId': low,
                    'lowTierFallback': scene['fallback']}
    print(file, 'same' if packed == ref else 'DIFFERENT', len(packed), 'tiers', flush=True)
(ROOT / 'evidence' / stage / 'scene-check.json').write_text(json.dumps(report, indent=1) + '\n', encoding='utf8')
assert all(r['sameAsMain'] for r in report.values())
print(len(report), 'scenes decode the same as main')
