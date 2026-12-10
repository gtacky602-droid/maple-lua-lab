"""Read R521's actual swipe artwork into the isolated P2 fight runtime."""
import difflib
import hashlib
import json
import subprocess
from pathlib import Path
import p2_wolf_r518_cue as charge

SOURCE="a8de44c756841497c6b2a8d4e9012fe46015de96"
OUT=Path(__file__).resolve().parents[1]/"evidence/p2-wolf-human-policy/swipe-r521"

def mark(frame):
    shapes=frame.get("draws",[])
    for color in ("#a0e9fb","#ffdfa1"):
        pieces=[d for d in shapes if d.get("kind")=="rect" and d.get("color")==color]
        tops=[d for d in pieces if d["y"]==410 and d["h"]==2 and d["w"]>10]
        if len(tops)!=1:continue
        top=tops[0]
        left,right=top["x"],top["x"]+top["w"]
        if not any(d["y"]==478 and d["x"]==left and d["w"]==top["w"] for d in pieces):continue
        edges={d["x"] for d in pieces if d["y"]==410 and d["w"]==2 and d["h"]==70}
        if not {left,right-2}<=edges:continue
        if not any(d["y"]==474 and d["h"]==3 and d["w"]<=6 for d in pieces):continue
        return dict(kind="WA01-floor",points=[],lowNear=False,highNear=False,shade=color,bounds=[left,right,410,480])
    return None

def overlay(root,directory):
    original=charge.overlay(root,directory/"r518-parent")
    canonical=subprocess.check_output(["git","show",SOURCE+":weekly-andrius.lua"],cwd=root).decode()
    suffix=" -- Charge path shared"
    start=" local function drawSpinZone"
    new_start=" local function swipeBounds"
    artwork=canonical[canonical.index(new_start):canonical.index(suffix)]
    merged=subprocess.check_output(["git","show","origin/main:weekly-andrius.lua"],cwd=root).decode()
    if artwork not in merged:raise RuntimeError("Await merged R521 source")
    old=original[original.index(start):original.index(suffix)]
    result=original.replace(old,artwork)
    previous="   local tellEnd=({swipe=72,tail=84,leap=120})[m]"
    assert previous in result
    result=result.replace(previous,previous.replace("swipe=72,","")).replace("   drawSpinZone(layer,c,spec.floorY,s.camera,rect)","   drawMeleeZone(layer,c,spec.floorY,s.camera,rect)")
    sha=lambda s:hashlib.sha256(s.encode()).hexdigest()
    (directory/"overlay.patch").write_text("".join(difflib.unified_diff(original.splitlines(True),result.splitlines(True),fromfile="r518/weekly-andrius.lua",tofile="r521/weekly-andrius.lua")),encoding="utf8")
    (directory/"sources.json").write_text(json.dumps(dict(source=SOURCE,old=sha(original),new=sha(result),artwork=sha(artwork),damageTicks=[60,71],oldFirst=36,newFirst=1),indent=2)+"\n",encoding="utf8")
    return result

def instrument(driver):
    anchor="  if(end)return {seed"
    assert anchor in driver
    # The benchmark endpoint steps three ticks. Keep all terminal events and read the next batch
    # after sealing the original end, including the game's own automatic KO/return behavior.
    driver=driver.replace(anchor,"""  let afterEnd=null;
  if(end){
   const after=await fetch("/api/frame",{method:"POST",headers:{"Content-Type":"application/json","X-Lab-Benchmark":"projection-v1","X-Lab-Event-After":String(seq)},body:JSON.stringify({session:sid,steps:3,input:{},actions:[],render:"sprite"})});
   if(!after.ok)throw Error("terminal verification "+after.status);
   const tail=await after.json();
   afterEnd={events:Object.values(tail.events??{}),party:tail.actors.map(a=>a.hp),time:tail.t,location:tail.story?.node,returns:tail.returns,bossStatus:tail.weeklyBoss?.status};
  }
  if(end)return {afterEnd,terminalEvents:Object.values(f.events??{}),seed""")
    return driver

def combined(driver):
    """Trace visible intent and remove redundant same-packet action edges."""
    driver=driver.replace(" const queue=", """ const inputCheck={packets:0,overlap:0,opposite:0,jumpDrop:0,repeated:{},cueDecisions:[]};
 let lastIntent=null;
 const queue=""")
    anchor='  steer.push('
    block="""  inputCheck.packets++;
  const bladeVisible=!!(obs?.blade && (Object.keys(obs.blade.bands).length || obs.blade.shots.length));
  const clawVisible=obs?.cue==="WA01-floor";
  if(bladeVisible && clawVisible)inputCheck.overlap++;
  if(keys.left && keys.right)inputCheck.opposite++;
  if((keys.jump || acts.includes("jump")) && acts.includes("drop"))inputCheck.jumpDrop++;
  for(const [i,k] of acts.entries())if(acts.indexOf(k)!==i)inputCheck.repeated[k]=(inputCheck.repeated[k]??0)+1;
  acts=[...new Set(acts)];
  const intent=bladeVisible?"blade":clawVisible?"claw":null;
  if(intent && intent!==lastIntent)inputCheck.cueDecisions.push({intent,seen:obs.tick,cast:obs.castTick,decided:tick,delivered:tick+lag,keys:{...keys},acts:[...acts],actor:a.id,shade:obs.shade,bands:obs.blade?.bands,bounds:obs.bounds});
  lastIntent=intent;
"""
    assert driver.count(anchor)==1
    return driver.replace(anchor,block+anchor).replace("milestones,cues,usage,blades};","milestones,cues,usage,blades,inputCheck};")
