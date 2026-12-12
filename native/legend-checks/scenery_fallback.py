"""Which scene file each story node draws in a packed stage (MapleView sceneryFile for a story node
without a sceneZones entry): sceneryByName[node.scenery] or mapBackdrop[node] or mondstadt.

usage: scenery_fallback.py <stage dir> <stage> <out.json>
"""
import json, re, sys
from pathlib import Path
from unittest.mock import patch

root, stage, out = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3])
sys.path.insert(0, str(root.parent / 'maple-native-r394-companion-ai'))
import verify
verify.ROOT = root
driver = root.parent / 'maple-native-r382-four-attack-cues' / 'verify.py'
read_text = Path.read_text
coding = """
archiveHooks={}
archivePush={}
function script:RegisterServerSignalHandler(name,handler) archiveHooks[name]=handler end
function script:UnregisterServerSignalHandler(name) archiveHooks[name]=nil end
function game.ServerSignal(name)
 local msg={name=name,args={}}
 function msg:AddInt(x) self.args[#self.args+1]=x end
 function msg:AddIntList(x) self.args[#self.args+1]=x end
 function msg:AddString(x) self.args[#self.args+1]=x end
 function msg:SendSignal() archivePush[#archivePush+1]=self end
 return msg
end
"""
def inject(file, *a, **k):
    o = read_text(file, *a, **k)
    return o.replace('ctx=lua.eval(', f'lua.execute({coding!r})\nctx=lua.eval(') if file == driver else o
with patch.object(Path, 'read_text', inject):
    ctx, lua = verify.get(stage)
view = (root / 'work' / stage / 'work/readback/MapleView.lua').read_text(encoding='utf8')
block = view.split('local sceneryByName={\n', 1)[1].split('\n}', 1)[0]
by_name = dict(re.findall(r'\["([^"]+)"\]="([^"]+)"', block))
zones_block = view.split('local sceneZones={\n', 1)[1].split('\n}', 1)[0]
zones = dict(re.findall(r'\["([^"]+)"\]="([^"]+)"', zones_block))
rows = lua.eval('''function(ctx)
 local t={}
 for _,n in ipairs(ctx.refs[78].nodes) do t[#t+1]=n.id..'\\t'..tostring(n.scenery)..'\\t'..tostring(ctx.mapBackdrop[n.id]) end
 return table.concat(t,'\\n') end''')(ctx)
result = {}
for line in rows.split('\n'):
    node, key, backdrop = line.split('\t')
    result[node] = zones.get('story:' + node) or by_name.get(key) or (backdrop if backdrop != 'nil' else None) or 'mondstadt-background.png'
out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + '\n', encoding='utf8')
print(len(result))
