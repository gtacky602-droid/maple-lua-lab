"""Apply the submitted charge shell to an R517 diagnostic drawing without replacing P2 combat."""
import difflib
import hashlib
import json
import subprocess
from pathlib import Path
import p2_wolf_r517_cue as spin

R518='e19a560412b1a04fc22ec48f1f133055c9d1a361'
def mark(frame):
    for shade in ('#aff2ff','#ffe0ad'):
        pieces=[d for d in frame.get('draws',[]) if d.get('kind')=='rect' and d.get('color')==shade and 404<=d['y'] and d['y']+d['h']<=480]
        if len(pieces)<8:continue
        # Require the rounded cap to widen toward the center, and both its floor and top rows.
        def extent(y):
            xs=[d for d in pieces if d['y']<=y<d['y']+d['h']]
            return [min(d['x'] for d in xs),max(d['x']+d['w'] for d in xs)] if xs else None
        top,middle,bottom=extent(404),extent(442),extent(479)
        if top and middle and bottom and top==bottom and middle[0]<top[0] and middle[1]>top[1]:
            return dict(kind='WA04-floor',shade=shade,bounds=[*middle,404,480],points=[],lowNear=False,highNear=False)
    return None

def overlay(root,out):
    original=spin.overlay(root,out/'r517-parent')
    standard=subprocess.check_output(['git','show',R518+':weekly-andrius.lua'],cwd=root).decode()
    head=' -- Charge path shared';end=' local function start(s,w,spec,id)'
    artwork=standard[standard.index(head):standard.index(end,standard.index(head))]
    old='   drawSpinZone(layer,c,spec.floorY,s.camera,rect)'
    prev='   local tellEnd=({swipe=72,tail=84,leap=120,dash=108})[m]'
    state='   capsule(s,w,c.seen[1],c.lastX or c.origin,e.x,442,38,m.damage);c.lastX=e.x'
    assert all(original.count(key)==1 for key in (end,old,prev,state))
    result=original.replace(end,artwork+end).replace(old,'   drawChargeZone(layer,c,s.camera,rect)\n'+old).replace(prev,prev.replace(',dash=108',''))
    # Record endpoints for the artwork without changing the original motion, predicate or damage call.
    result=result.replace(state,'   c.dashFrom,c.dashTo=c.lastX or c.origin,e.x\n'+state)
    sha=lambda s:hashlib.sha256(s.encode()).hexdigest()
    (out/'overlay.patch').write_text(''.join(difflib.unified_diff(original.splitlines(True),result.splitlines(True),fromfile='r517/weekly-andrius.lua',tofile='r518/weekly-andrius.lua')),encoding='utf8')
    (out/'overlay-source.json').write_text(json.dumps(dict(commit=R518,r517Parent=sha(original),r518Lua=sha(result),artwork=sha(artwork),parentLock=42,standardLock=24,impact=[84,107]),indent=2)+'\n',encoding='utf8')
    return result


def walk_policy(driver):
    """Use the edges of the first visible charge warning to choose a walk destination."""
    start=" const decide="
    anchor="  if(a.id===1 && Math.abs"
    assert driver.count(start)==driver.count(anchor)==1
    return driver.replace(start," let escape=null;\n"+start).replace(anchor,"""  if(obs?.cue==="WA04-floor" && obs.bounds?.length===4) {
   if(escape===null && obs.shade==="#aff2ff"){
    const [lo,hi,top]=obs.bounds;
    const exits=[Math.max(20,lo-18),Math.min(940,hi+18)].filter(x=>x+10<=lo || x-10>=hi);
    const safe=a.y<=top || a.x+10<=lo || a.x-10>=hi;
    escape=safe?a.x:exits.sort((x,y)=>Math.abs(x-a.x)-Math.abs(y-a.x))[0];
    if(cues.length)Object.assign(cues.at(-1),{actor:a.id,x:a.x,y:a.y,exit:escape});
   }
   if(escape!=null){
    delete keys.left;delete keys.right;delete keys.jump;
    acts=acts.filter(v=>v!=="jump" && v!=="drop");
    if(Math.abs(a.x-escape)>3)keys[a.x<escape?"right":"left"]=true;
   }
  }else{escape=null;}
"""+anchor)
