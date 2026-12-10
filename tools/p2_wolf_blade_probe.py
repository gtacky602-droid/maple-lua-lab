"""WA08 measurement attached to the normal P2 Web frame and inputs."""
import gzip
import json
from pathlib import Path

OUT=Path(__file__).resolve().parents[1]/"evidence/p2-wolf-human-policy/blade-followup"

def observe(frame):
    marks=frame.get("draws",[])
    bands={}
    for y in (355,452):
        xs=[r["x"] for r in marks if r.get("color")=="#b9f4d966" and r.get("y")==y and r.get("w")==9 and r.get("h")==3 and r["x"]+9>0 and r["x"]<960]
        if xs:bands[str(y)]=[max(0,min(xs)),min(960,max(xs)+9)]
    shots=[[r["x"]+6,r["y"]+24] for r in marks if r.get("color")=="#b9f4d9" and r.get("w")==12 and r.get("h")==48 and r["x"]+12>0 and r["x"]<960]
    return dict(bands=bands,shots=shots,active=frame["active"])

def attach(env):
    return env["lua"].execute("""return function(C)
    local log,base={},C.damageActor
    C.damageActor=function(s,a,amount,source,blockable,tell,skill)
      if skill~='WA08' then return base(s,a,amount,source,blockable,tell,skill) end
      local active=s.active
      local w=C.currentWeeklyBoss(s)
      local t=w.cast.tick
      local x,y,ground,hp=a.x,a.y,a.ground,a.hp
      local result=base(s,a,amount,source,blockable,tell,skill)
      if hp>a.hp then log[#log+1]={time=s.t,cast=t,active=active,actor=a.id,x=x,y=y,ground=ground,
        hp=hp,remaining=a.hp,boltX=source.x,boltY=source.y-30} end
      return result
    end
    return log
    end""")(env["core"])

def instrument(driver,plan):
    trace=' const queue='
    assert driver.count(trace)==1
    driver=driver.replace(trace," const blades=[];let bladeStart=null,bladeExit=null;\n"+trace)
    anchor="  if(a.id===1 && Math.abs"
    if plan in ("retreat","oneway","cuejump"):
        driver=driver.replace(anchor,"""  if(obs?.blade && (Object.keys(obs.blade.bands).length || obs.blade.shots.length)){
   // Read the extent before moving. All input still traverses the ordinary delayed queue.
   if(bladeStart===null && obs.blade.bands["452"]){
    bladeStart=obs.tick;
    const [lo,hi]=obs.blade.bands["452"];
    const exits=[Math.max(20,lo-38),Math.min(940,hi+38)].filter(x=>x<=lo-28||x>=hi+28);
    if(a.x<lo-28||a.x>hi+28)bladeExit=a.x;
    else bladeExit=exits.sort((x,y)=>Math.abs(a.x-x)-Math.abs(a.x-y))[0]??null;
   }
   if(bladeExit!==null){
    delete keys.left;delete keys.right;delete keys.jump;
    acts=acts.filter(x=>x!=="drop" && x!=="jump");
    if(Math.abs(a.x-bladeExit)>6)keys[a.x<bladeExit?"right":"left"]=true;
    const from=obs.tick-bladeStart;
    // The warning actually draws both lanes and prints low -> high -> low at 1.5 s intervals.
    // Use the public first warning, then jump low on approach; descend for the high follow-up.
    if(a.y<390 && a.ground && from>=80 && from<165)acts.push("drop");
    const nearLow=obs.blade.shots.some(([x,y])=>y===452&&Math.abs(a.x-x)<470);
    if(a.y>=390 && ((from<80 || from>=165) && nearLow)){keys.jump=true;if(a.ground)acts.push("jump");}
   }
  }else if(!obs?.blade){bladeStart=null;bladeExit=null;}
"""+anchor)
    if plan in ("oneway","cuejump"):
        driver=driver.replace("let bladeStart=null,bladeExit=null","let bladeStart=null,bladeExit=null,exitSide=0,edge=null")
        old="   if(bladeExit!==null){"
        driver=driver.replace(old,"""   if(bladeStart===obs.tick && bladeExit!==null){
    const [lo,hi]=obs.blade.bands["452"];
    exitSide=bladeExit<(lo+hi)/2?-1:1;
    edge=exitSide===1?hi:lo;
   }
"""+old)
        driver=driver.replace('if(Math.abs(a.x-bladeExit)>6)keys[a.x<bladeExit?"right":"left"]=true;', 'const distance=exitSide*(a.x-edge);if(distance<80)keys[exitSide===1?"right":"left"]=true;')
        driver=driver.replace('if(a.y<390 && a.ground && from>=80','if(distance<30 && a.y<390 && a.ground && from>=80')
        driver=driver.replace('if(a.y>=390 && ((from<80','if(distance<30 && a.y>=390 && ((from<80')
    if plan=="cuejump":
        anchor='    const nearLow=obs.blade.shots.some'
        assert driver.count(anchor)==1
        driver=driver.replace(anchor,"""    // A ground-line warning is visible before the first blade itself appears.
    // Start a normal held jump on the first available floor, then release at 42 observed ticks.
    if(from<42 && distance<30 && a.y>370){
     keys.jump=true;
     if(a.ground)acts.push("jump");
    }
"""+anchor)
    driver=driver.replace("  let kill=false;", """  if(w.move==="WA08")blades.push({tick,cast:w.tick,view:w.blade,poses:f.actors.map(a=>[a.x,a.y,a.ground,a.hp]),keys:input,actions});
  let kill=false;""")
    driver=driver.replace("milestones,cues,usage};","milestones,cues,usage,blades};").replace("observations.push({tick,","observations.push({tick,blade:w.blade,")
    return driver

def save_frame(frame,key,folder=None):
    path=(folder or OUT/"captures")/(key+".json.gz")
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():return
    graph=path.parent/"story-graph.json.gz"
    if folder:graph=OUT/"captures/story-graph.json.gz"
    if "storyGraph" in frame:
        data=frame.pop("storyGraph")
        if graph.exists():assert json.loads(gzip.decompress(graph.read_bytes()))==data
        else:graph.write_bytes(gzip.compress(json.dumps(data,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode(),mtime=0))
    path.write_bytes(gzip.compress(json.dumps(frame,ensure_ascii=False,separators=(",",":")).encode(),mtime=0))

def terminal_guard(driver):
    """Store genuine kill/party KO events when the encounter disappears during the three-tick batch."""
    anchor='  if(w.move==="WA08")blades.push'
    assert driver.count(anchor)==1
    driver=driver.replace(anchor,'  if(w?.move==="WA08")blades.push')
    driver=driver.replace("&&w.hp<=first.hp*p/100","&&w && w.hp<=first.hp*p/100")
    driver=driver.replace('kill||w.hp===0','kill||w?.hp===0').replace('w.status==="failed"','w?.status==="failed"').replace('tick>=cap*60?"censored"', '!w||tick>=cap*60?"censored"')
    driver=driver.replace('bossHP:w.hp,party:', 'bossHP:w?.hp??(kill?0:null),exitEvent:!w?Object.values(f.events??{}):null,party:')
    return driver
