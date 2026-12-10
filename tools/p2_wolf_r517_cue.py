"""Read the R517 spin drawing from its merge commit and overlay only that drawing on a temporary P2 copy."""
import difflib
import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

R517='fa7761909954b9d5dfd83c4a820ee079d1a47540'
PAINT={'#85e5ff','#ffe5bf'}
def mark(frame):
    w=frame.get('weeklyBoss') or {}
    shapes=[d for d in frame.get('draws',[]) if d.get('kind')=='rect' and d.get('color') in PAINT]
    for shade in sorted(PAINT):
        glyphs=[d for d in shapes if d['color']==shade]
        rims=[d for d in glyphs if d['h']==2 and d['w']>=100]
        walls=[d for d in glyphs if d['w']==2 and d['h']==120]
        dashes=[d for d in glyphs if d['h']==3 and d['w']<=6]
        if len(rims)==2 and len(walls)==2 and len(dashes)>=4:
            xs=sorted(b['x'] for b in walls)
            return {'kind':'WA05-floor','shade':shade,'bounds':[xs[0],xs[1]+2],'points':[],'lowNear':False,'highNear':False}
    return None

def overlay(root,dest):
    source=root/'weekly-andrius.lua'
    original=source.read_text(encoding='utf8')
    canonical=subprocess.check_output(['git','show',R517+':weekly-andrius.lua'],cwd=root).decode('utf8')
    start=' -- Spin warning and contact share'
    end=' local function start(s,w,spec,id)'
    artwork=canonical[canonical.index(start):canonical.index(end,canonical.index(start))]
    assert 'local function spinBounds' in artwork and 'local function drawSpinZone' in artwork
    assert original.count(end)==1 and 'drawSpinZone' not in original
    old='   local tellEnd=({swipe=72,tail=84,spin=108,leap=120,dash=108})[m]'
    new='   drawSpinZone(layer,c,spec.floorY,s.camera,rect)\n'+old.replace('spin=108,','')
    assert canonical.count(new)==original.count(old)==1
    result=original.replace(end,artwork+end).replace(old,new)
    dest.mkdir(parents=True,exist_ok=True)
    sha=lambda s:hashlib.sha256(s.encode()).hexdigest()
    diff=''.join(difflib.unified_diff(original.splitlines(True),result.splitlines(True),fromfile='frozen/weekly-andrius.lua',tofile='diagnostic/weekly-andrius.lua'))
    (dest/'overlay.patch').write_text(diff,encoding='utf8')
    (dest/'overlay-source.json').write_text(json.dumps(dict(sourceCommit=R517,baseLua=sha(original),overlayLua=sha(result),r517Art=sha(artwork),parametersChanged=[]),indent=2)+'\n',encoding='utf8')
    return result

class TemporaryArt:
    def __init__(self,root,out,build=overlay):
        self.root=root;self.out=out;self.build=build
    def __enter__(self):
        self.folder=TemporaryDirectory()
        copy=Path(self.folder.name)/'weekly-andrius.lua'
        copy.write_text(self.build(self.root,self.out),encoding='utf8')
        read=Path.read_text
        source=(self.root/'weekly-andrius.lua').resolve()
        def use(file,*args,**kwargs):
            return read(copy if file==source else file,*args,**kwargs)
        self.patcher=patch.object(Path,'read_text',use)
        self.patcher.start()
        return self
    def __exit__(self,*exc):
        self.patcher.stop()
        self.folder.cleanup()

def instrument(driver):
    old='    cues.push({seen:obs.tick,decided:tick,move:obs.move,cue:source});'
    new='    cues.push({seen:obs.tick,decided:tick,delivered:tick+lag,castTick:obs.castTick,shade:obs.shade,bounds:obs.bounds,move:obs.move,cue:source});'
    assert driver.count(old)==1
    anchor='observations.push({tick,move:w.move,cue:cue?.kind'
    assert driver.count(anchor)==1
    return driver.replace(old,new).replace(anchor,'observations.push({tick,castTick:w.tick,shade:cue?.shade,bounds:cue?.bounds,move:w.move,cue:cue?.kind')
