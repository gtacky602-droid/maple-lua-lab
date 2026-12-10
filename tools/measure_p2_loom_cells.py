"""Battle the actual tandem shuttles and boss core with Sol's opt-in Lv34 equipment."""
import argparse
from contextlib import nullcontext
import gzip
import hashlib
import json
import sys
import threading
from pathlib import Path

p=argparse.ArgumentParser()
p.add_argument("--game-root",type=Path,required=True)
p.add_argument("--sol",type=Path,required=True)
p.add_argument("--out",type=Path,required=True)
p.add_argument("--gear",choices=["behind","standard","ahead"],required=True)
p.add_argument("--party",choices=["solo","beidou","companion"],required=True)
p.add_argument("--cap",type=int,default=600)
p.add_argument("--boss",default="original-twin-shuttle-loom")
p.add_argument("--reuse-formal",action="store_true")
p.add_argument("--stygian-mode",choices=("normal","hard"))
p.add_argument("--farka-cue",type=int,nargs=2,metavar=("REACTION","DELAY"))
p.add_argument("--cue-policy",choices=("retreat","near-edge","control","safe-edge"),default="retreat")
p.add_argument("--farka-display", choices=("frozen","r510","r523"), help="Use the archived Farka drawing and enable pre-cast observation")
p.add_argument("--cue-skill",choices=("regular","expert"),default="regular")
p.add_argument("--farka-all-keys",action="store_true",help="Buffer normal attacks and movement as well as escape keys")
p.add_argument("--sample-ticks",type=int,choices=(1,3),default=3)
p.add_argument("--seed",type=int,default=222497079)
a=p.parse_args()
if a.cue_policy=="safe-edge" and not a.farka_all_keys:
    p.error("--cue-policy safe-edge requires --farka-all-keys")
if (a.farka_display or a.farka_all_keys or a.cue_skill!="regular") and not a.farka_cue:
    p.error("--farka-display and --cue-skill require --farka-cue")
root=a.game_root;sys.path[:0]=[str(root/"tools"),str(root),str(a.sol)]
import measure_p2_boss_web as b
import p2_web_trial
import simulate as sol
identity=a.boss
values=(a.sol/"proposed-values.json").read_bytes()
layer="stygian" if a.stygian_mode else "weekly"
proposal_id=f"{identity}:{a.stygian_mode}" if a.stygian_mode else identity
proposal=next(row for row in json.loads(values)[layer+"_bosses"] if row["id"]==proposal_id)
if a.stygian_mode:
    match=json.loads((root/"content/stygian-matches.json").read_bytes())["matches"][identity]
    game=next(x for x in match["modes"] if x["id"]==a.stygian_mode)
else:
    game=next(row for row in json.loads((root/"content/weekly-boss-spawns.json").read_bytes())["weeklyBosses"] if row["id"]==identity)
level=proposal["level_used"]
assert level==game["level"] and game["hp"]==proposal["current"]["hp"]
source=p2_web_trial.read_proposals
def override(r):
    data=source(r); data[layer]=proposal; return data
p2_web_trial.read_proposals=override
rules=json.loads((a.sol/"results.json").read_bytes())["p2_rules"]
stats=sol.party_for(level,a.gear,"duo",rules)
def items(gear):
    definition=sol.A["gear_tiers"][gear]
    if definition.get("artifact_from_level") is None or level<definition["artifact_from_level"]: return None
    rarity=sol.pick(definition["rarity_by_level"],level)
    enhance=definition["enhance"]
    if enhance=="max": enhance=sol.FX["artifacts"]["caps"][str(rarity)]
    return level+definition["item_level_offset"],rarity,enhance,len(definition["slots"])
ally=sol.pick(sol.A["companion_by_level"],level)
weapons=json.loads((root/"content/weapon-settings.json").read_bytes())["items"]
bound=next(w for w in weapons if w.get("bound")==ally)
quest=next(q for q in json.loads((root/"content/story-graph.json").read_bytes())["quests"] if q["id"]==bound["quest"] and q.get("join")==ally)
sol_flower=sol.FX["companions"][ally]["flower_hp"]
game_flower=(bound.get("starterFlower") or quest["starter"]["flower"])["hp"]
sol_ally_hp=stats[1]["maxhp"]
if a.gear!="ahead":
    stats[1]["maxhp"]+=game_flower-sol_flower
weapon=sol.pick(sol.A["sword_by_level"],level)
weapon_quest=next(w for w in weapons if w["id"]==weapon).get("quest",ally+"-join")
party="solo" if a.party=="solo" else ally
case=dict(boss=identity,level=level,ally=ally,starterQuest=quest["id"],allyWeapon=sol.FX["companions"][ally]["weapon"],limit=proposal["P2"].get("limit_seconds"),mode="story",gear=a.gear,
          weapon=weapon,weaponQuest=weapon_quest,
          upgrades=sol.A["gear_tiers"][a.gear]["weapon_tier"],allyUpgrades=5 if a.gear=="ahead" else 0,
          heroItems=items(a.gear),allyItems=items("standard") if a.gear=="ahead" else None,
          expected={"p2":[*[ [actor["atk"],actor["maxhp"]] for actor in stats],proposal["P2"]["hp"]]})
if level<20 and a.gear=="standard": case["upgrades"]=min(5,level//4)
entry=next(x for x in b.roster() if x["bossId"]==identity)
if a.stygian_mode:entry.update(level=level,mode=a.stygian_mode)
script=(root/"tools/web_boss_driver.js").read_text(encoding="utf8")
if a.farka_cue:
    assert identity=="farka" and a.stygian_mode=="hard"
    script=script.replace("timingProfile ? 3 : 6",f"timingProfile ? {a.sample_ticks} : 6")
    point='    if(timingProfile && bossId==="xbalanque"){'
    assert script.count(point)==1
    controller = Path(__file__).with_name("farka_visible_walk.js").read_text(encoding="utf-8-sig")
    if a.farka_display:
        terminal = "...(timingProfile ? {timingProfile,responseLog} : {}),"
        assert script.count(terminal) == 1
        script = script.replace(terminal, terminal + "terminalState:{status:v.status,remaining:v.remaining,phase:v.phase,returns:f.returns,initialReturns},")
        old = "    const areas = Object.values(v.areas ?? {});"
        assert controller.count(old) == 1
        controller = controller.replace(old, """
    const castAreas = Object.values(v.areas ?? {});
    const forecast = v.slashPreview && !castAreas.some(z => z.active);
    const areas = forecast ? [v.slashPreview] : castAreas;
    const observedMove = forecast ? "FK01" : current;
""").replace("warning.move !== current", "warning.move !== observedMove").replace("move:current, actor:body.id", "move:observedMove, forecast:Boolean(forecast), actor:body.id")
    if a.farka_display=="r523" and not a.farka_all_keys:
        controller=controller.replace("const forecast = v.slashPreview", "const outline = v.crossPreview ?? v.slashPreview; const forecast = outline")
        controller=controller.replace("[v.slashPreview]","[outline]").replace('forecast ? "FK01"', 'forecast ? (v.crossPreview ? "FK04" : "FK01")')
    if a.farka_all_keys:
        if not a.farka_display or a.cue_policy not in ("near-edge","safe-edge"):
            p.error("--farka-all-keys requires a recorded display and near-edge policy")
        from p2_farka_delayed_input import delayed_driver
        script=delayed_driver(script,*a.farka_cue,interval={"regular":21,"expert":12}[a.cue_skill], stop_at_edge=a.cue_policy=="safe-edge")
    else:
        script=script.replace(point, controller+"\n"+point)
anchor="    let holdInteract = false;"
assert script.count(anchor)==1
if identity=="original-twin-shuttle-loom": script=script.replace(anchor,"""    if (boss.stage==="sealed") {
      const live=Object.values(boss.shuttles??{}).filter(s=>!s.broken && s.hp>0);
      live.sort((left,right)=>Math.abs(left.x-a.x)-Math.abs(right.x-a.x));
      if(live.length) dest=live[0].x+(a.x<=live[0].x?-32:32);
    } else if(boss.stage==="open") {
      const parts=Object.values(boss.shuttles??{});
      if(parts.length===2) dest=(parts[0].x+parts[1].x)/2+(a.x<480?-32:32);
    }
"""+anchor)
a.out.mkdir(parents=True,exist_ok=True)
display_context = nullcontext(None)
if a.farka_display:
    from p2_farka_recorded_display import mount_farka_scripts
    display_context = mount_farka_scripts(root, a.farka_display)
with display_context as shown, b.LabServer(("127.0.0.1",0),b.Quiet,daily_path=":memory:",ranking_path=":memory:",p2_trial=True) as host,b.sync_playwright() as pw:
    threading.Thread(target=host.serve_forever,daemon=True).start()
    chrome=pw.chromium.launch(channel="chrome",headless=True,args=["--disable-gpu"])
    page=chrome.new_page();page.route("**/probe",lambda route:route.fulfill(status=200,body="<title>Loom</title>",content_type="text/html"))
    page.goto(f"http://127.0.0.1:{host.server_port}/probe")
    for skill,decision in [("novice",36),("regular",21),("expert",12)]:
        if a.farka_cue and skill!=a.cue_skill: continue
        if a.reuse_formal and identity in ("boss-29020101","original-tide-surveyor") and a.gear=="standard" and party==ally and skill in ("regular","expert"):
            continue
        if a.reuse_formal and proposal_id=="beidou:hard" and a.gear=="ahead" and party==ally and skill=="expert":
            continue
        file=a.out/f"{skill}-{a.gear}-{party}.json.gz"
        if file.exists():
            if shown:
                recorded = json.loads(gzip.decompress(file.read_bytes()))
                assert recorded["farkaDisplay"] == shown[0]
                assert recorded["driverSha256"] == hashlib.sha256(script.encode()).hexdigest()
                assert recorded["result"]["seed"] == a.seed and recorded["result"]["gear"] == a.gear
                assert recorded["result"]["timingProfile"] == dict(reaction=a.farka_cue[0],delay=a.farka_cue[1],policy=a.cue_policy)
            continue
        seed=a.seed
        sid=page.evaluate("async()=>(await(await fetch('/api/frame',{method:'POST',body:JSON.stringify({steps:0})})).json()).session")
        with b.LOCK:
            if quest["id"]!=ally+"-join":
                session=b.SESSIONS[sid];state=session["state"]
                session["core"].action(state,"story_start")
                state.story.quests[quest["id"]]=session["lua"].table_from({"status":"complete","cycles":1,"count":4})
            if a.stygian_mode:
                from prepare_p2_stygian import prepare
                receipt=prepare(b,sid,case,match,a.stygian_mode,seed,party)
            else:
                receipt=b.prepare(sid,case,entry,"p2",seed)
            receipt["starterAudit"]={"quest":quest["id"],"solFlowerHP":sol_flower,"gameFlowerHP":game_flower,"solAllyHP":sol_ally_hp,"gameAllyHP":receipt["actors"][1][1]}
            assert receipt["allyWeapon"]==sol.FX["companions"][ally]["weapon"]
            if a.party=="solo":
                state=b.SESSIONS[sid]["state"];state.actors[2].hp=0
        row=page.evaluate(script,dict(**entry,skill=skill,gear=a.gear,party=party,seed=seed,sid=sid,maxTicks=a.cap*60,timingProfile=dict(reaction=a.farka_cue[0],delay=a.farka_cue[1],policy=a.cue_policy) if a.farka_cue else None,decisionTicks=decision,eventTrace=True,readMechanics=True,collectMoths=(identity!="original-twin-shuttle-loom"),compactFrames=True))
        assert row["opening"]["node"]==entry["node"] and row["opening"]["bossHp"]==proposal["P2"]["hp"]
        assert (row["opening"]["allyHp"]==0)==(a.party=="solo")
        assert row["outcome"] in ["win","loss","timeout"]
        result=dict(variant="p2",setup=receipt,result=row,proposal=proposal,sourceSha256=hashlib.sha256(values).hexdigest(),
                    driverSha256=hashlib.sha256(script.encode()).hexdigest(),capSeconds=a.cap)
        if shown:
            metadata, used = shown
            assert used == set(metadata['luaSha256Normalized'])
            result['farkaDisplay'] = metadata
            assert row['terminalState'].get('returns') is not None
        file.write_bytes(gzip.compress(json.dumps(result,ensure_ascii=False,separators=(",",":")).encode(),mtime=0))
        print(skill,a.gear,a.party,row["outcome"],round(row["simulatedSeconds"],2),flush=True)
    chrome.close();host.shutdown()
