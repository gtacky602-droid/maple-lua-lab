"""Measure actual loopback Web frames. Run from the lab root; see the evidence README."""
import argparse
from collections import deque
import hashlib
from functools import cache
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

HARNESS_ROOT = Path(__file__).resolve().parents[1]
runtime_options = argparse.ArgumentParser(add_help=False)
runtime_options.add_argument("--game-root",type=Path,default=HARNESS_ROOT)
ROOT = runtime_options.parse_known_args()[0].game_root.resolve()
sys.path.insert(0, str(ROOT))
from experience import LEVELS
from runtime import native, runtime
from server import Handler, LabServer, LOCK, SESSIONS
from playwright.sync_api import sync_playwright

OUT = HARNESS_ROOT / "evidence/web-boss-combat"
SKILLS = ("novice", "regular", "expert")
GEAR = ("early", "current", "advanced")
PARTIES = ("solo", "amber")
BUILD = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
def content(name):
    return json.loads((ROOT / "content" / name).read_text(encoding="utf-8"))


def roster():
    weekly = {s["id"]: s for s in content("weekly-boss-spawns.json")["weeklyBosses"]}
    stygian = content("stygian-matches.json")["matches"]
    result = []
    for row in content("encounters.json")["encounters"]:
        if row["kind"] == "weekly":
            spec = weekly[row["id"]]
            result.append(dict(bossId=row["id"], kind="weekly", node=spec["node"], innerNode=spec.get("innerNode"), level=spec["level"], entity=spec["entity"], mode="weekly-standard"))
    for row in content("stygian-encounters.json")["encounters"]:
        spec = stygian[row["id"]]
        level = next(r["level"] for r in spec["modes"] if r["id"] == "extreme")
        result.append(dict(bossId=row["id"], kind="stygian", node=spec["node"], level=level, entity=spec["entity"], mode="extreme"))
    return result


@cache
def gear_route_planner():
    lua, core = runtime()
    nodes = {node["id"]: node for node in content("story-graph.json")["nodes"]}
    arenas = {case["node"] for case in roster()}
    return lua, core, nodes, arenas


@cache
def open_field_paths(level):
    lua, core, nodes, arenas = gear_route_planner()
    state = core.new(12)
    core.action(state, "story_start")
    core.grantExp(state, LEVELS[level - 1]["maple_reference_total_exp_to_reach"], "quest")
    start = state.story.node
    paths = {start: ()}
    queue = deque([start])
    while queue:
        node_id = queue.popleft()
        for edge in nodes[node_id].get("exits", []):
            target = edge["to"]
            if target in paths or target in arenas or nodes[target].get("hiddenGroup"):
                continue
            if core.atlasGateRestriction(state, node_id, lua.table_from(edge, recursive=True), level, True):
                continue
            paths[target] = paths[node_id] + (target,)
            queue.append(target)
    return paths


@cache
def ordinary_gear_sources(legacy):
    nodes = {node["id"]: node for node in content("story-graph.json")["nodes"]}
    candidates = []
    for node_id, group in content("enemy-spawns.json")["nodes"].items():
        node = nodes[node_id]
        for enemy in group:
            level = enemy.get("level")
            role = enemy.get("expRole")
            if legacy:
                if level and role == "normal":
                    candidates.append((level, node_id, enemy["id"], 0))
                continue
            if node.get("hiddenGroup") or node.get("questField") or node.get("clearedBy") or node.get("barrier"):
                continue
            if enemy.get("dailyElite") or enemy.get("questPhase") or enemy.get("cargo"):
                continue
            design = enemy.get("designSpawn", "")
            imported = design.startswith("PLAN8-") and design.endswith("-ordinary")
            unnamed_field_mob = node.get("huntKind") == "field" and not enemy.get("name")
            if role == "normal" or (not role and (imported or unnamed_field_mob)):
                candidates.append((level or node["level"], node_id, enemy["id"], node["level"]))
    return candidates


@cache
def reachable_artifact(level, gear, legacy=False):
    # Level and rarity here represent one possible zero-delta drop.
    candidates = ordinary_gear_sources(legacy)
    desired=max(1,level+{"early":-30,"current":-20,"advanced":-10}[gear])
    if legacy:
        source,node,enemy,_=min(candidates,key=lambda rec:(abs(rec[0]-desired),rec))
    else:
        paths = open_field_paths(level)
        candidates = [row for row in candidates if max(row[0], row[3]) <= level and row[1] in paths]
        source,node,enemy,_=min(candidates,key=lambda rec:(abs(rec[0]-desired),len(paths[rec[1]]),rec))
    ranks=(3,4) if source<40 else (3,4,5) if source<160 else (4,5)
    rank=ranks[0] if gear=="early" else ranks[-1] if gear=="advanced" else ranks[len(ranks)//2]
    receipt = dict(node=node,enemyId=enemy,sourceLevel=source,dropDelta=0)
    if not legacy:
        receipt["gateRoute"] = list(paths[node])
    return min(220,source+20),rank,receipt


def setup(sid, case, gear, party, seed, arm_companion=False, legacy_gear=False):
    with LOCK:
        env = SESSIONS[sid]
        s, core, lua = env["state"], env["core"], env["lua"]
        core.action(s, "story_start")
        level = case["level"]
        core.grantExp(s, LEVELS[level - 1]["maple_reference_total_exp_to_reach"], "quest")
        item_level,rank,source=reachable_artifact(level,gear,legacy_gear)
        owners=(1,2) if arm_companion and party=="amber" else (1,)
        for owner in owners:
            s.active=owner
            for slot in range(1, 6):
                item_id=s.inventory.nextId
                assert core.giveArtifact(s, slot, item_level, rank)
                core.action(s, f"artifact_equip:{item_id}")
        s.active=1
        if party == "amber":
            s.story.quests["amber-join"] = lua.table_from({"status":"complete", "count":4, "cycles":1,
                "recovered":{"basket":True,"toolbox":True,"crate":True}}, recursive=True)
        core.enterStoryNode(s, case["node"])
        if case["kind"] == "stygian":
            core.action(s, f"stygian_start:{case['bossId']}:{case['mode']}:troupe")
        # Explicitly model single-actor and Amber party after arena initialization.
        s.actors[2].hp = s.actors[2].maxhp if party == "amber" else 0
        s.inventory.combatRng = seed
        items=native(s.inventory["items"])
        assert all(sum(item["owner"]==owner for item in items)==5 for owner in owners)
        return dict(equippedActors=list(owners),gearSource=source,itemLevel=item_level, rarity=rank, level=s.progression.level,
            equipped=native(s.inventory["items"]), actorStats=[dict(hp=a.hp, atk=a.atk, maxHp=a.maxhp)
            for a in (s.actors[1], s.actors[2])])


class Quiet(Handler):
    # Only this isolated benchmark server negotiates a compact HTTP response.
    # Handler.do_POST still executes the normal Lua steps and full frame renderer.
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True

    def send_json(self,status,result,ranking_cookie=None,*,frame=False):
        if frame and self.headers.get("X-Lab-Benchmark")=="projection-v1":
            fields=("session","storyGraphRevision","t","actors","boss","weeklyBoss","endgameRun","returns")
            compact={key:result[key] for key in fields if key in result}
            compact["story"]={"node":result.get("story",{}).get("node")}
            compact["progression"]={"level":result["progression"]["level"]}
            after=int(self.headers.get("X-Lab-Event-After","0"))
            events=result.get("events",[])
            compact["events"]=[event for event in events if event["seq"]>after]
            result=compact
        super().send_json(status,result,ranking_cookie,frame=frame)

    def log_request(self, *args):
        pass


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--game-root",type=Path,default=ROOT)
    parser.add_argument("--event-trace",action="store_true")
    parser.add_argument("--boss", action="append")
    parser.add_argument("--skill", choices=SKILLS, action="append")
    parser.add_argument("--gear", choices=GEAR, action="append")
    parser.add_argument("--party", choices=PARTIES, action="append")
    parser.add_argument("--seed", type=int, default=1103)
    parser.add_argument("--seconds", type=int, default=420)
    parser.add_argument("--repeat-seeds",type=int,default=1)
    parser.add_argument("--seed-scheme",choices=("consecutive","mixed"),default="consecutive")
    parser.add_argument("--kind",choices=("weekly","stygian"))
    parser.add_argument("--port", type=int, default=8967)
    parser.add_argument("--arm-companion",action="store_true")
    parser.add_argument("--legacy-gear-sources",action="store_true",
                        help="Reproduce the original explicit-role-only equipment pool for paired controls.")
    parser.add_argument("--compact-frames",action="store_true")
    parser.add_argument("--read-mechanics",action="store_true")
    parser.add_argument("--collect-moths",action="store_true",help="Use the crimson moth route during the Signora cocoon benchmark.")
    parser.add_argument("--capture-roster", action="store_true")
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--xbalanque-mode", choices=("normal","extreme"))
    parser.add_argument("--reaction-ticks",type=int,choices=(15,24))
    parser.add_argument("--input-delay",type=int,choices=(0,15,30))
    args = parser.parse_args()
    if (args.reaction_ticks is None)!=(args.input_delay is None):
        parser.error("--reaction-ticks and --input-delay must be supplied together")
    if (args.xbalanque_mode or args.reaction_ticks is not None) and args.boss!=["xbalanque"]:
        parser.error("The response profile requires --boss xbalanque")
    timing=None if args.reaction_ticks is None else {"reaction":args.reaction_ticks,"delay":args.input_delay}
    if args.collect_moths and not args.read_mechanics:
        parser.error("--collect-moths requires --read-mechanics")
    args.output.mkdir(parents=True, exist_ok=True)
    attempts = args.output / "attempts.ndjson"
    cases = roster()
    if args.xbalanque_mode:
        case=next(c for c in cases if c["bossId"]=="xbalanque")
        rule=next(m for m in content("stygian-matches.json")["matches"]["xbalanque"]["modes"] if m["id"]==args.xbalanque_mode)
        case.update(mode=rule["id"],level=rule["level"])
    dump(args.output / "scope.json", [dict(case, skill=skill, gear=gear, party=party)
         for case, skill, gear, party in itertools.product(cases, SKILLS, GEAR, PARTIES)])
    script = (HARNESS_ROOT / "tools/web_boss_driver.js").read_text(encoding="utf-8")
    flags = bytes([args.read_mechanics, args.arm_companion, args.collect_moths, args.legacy_gear_sources])
    timing_options = json.dumps([args.xbalanque_mode, timing]).encode()
    fingerprint = hashlib.sha256(Path(__file__).read_bytes() + script.encode("utf-8") + flags + timing_options).hexdigest()
    with LabServer(("127.0.0.1", args.port), Quiet, daily_path=":memory:", ranking_path=":memory:") as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])
        try:
            page = browser.new_page(viewport={"width":1200,"height":940})
            page.goto(f"http://127.0.0.1:{server.server_port}/")
            page.wait_for_function("window.lab?.frame",timeout=60000)
            # Stop the page's animation polling once it has rendered the opening screen.
            if args.capture_roster:
                capture_dir=args.output/"openings"
                capture_dir.mkdir(exist_ok=True)
                for first in cases:
                    if args.boss and first["bossId"] not in args.boss:
                        continue
                    # A fresh live page renders the real canvas with its ordinary animation loop.
                    live_page=browser.new_page(viewport={"width":1200,"height":940})
                    live_page.goto(f"http://127.0.0.1:{server.server_port}/")
                    live_page.wait_for_function("window.lab?.frame", timeout=60000)
                    live=live_page.evaluate("window.lab.frame.session")
                    setup(live,first,"current","solo",args.seed,args.arm_companion,args.legacy_gear_sources)
                    live_page.wait_for_function("node=>window.lab.frame.story?.node===node",arg=first["node"])
                    live_page.keyboard.down("d")
                    live_page.wait_for_timeout(180)
                    live_page.keyboard.up("d")
                    opened=live_page.evaluate("() => {const f=window.lab.frame,b=f.weeklyBoss||f.endgameRun;return {node:f.story.node, bossId:b.id||b.match, mode:b.mode||'weekly-standard', phase:b.phase,level:f.progression.level, t:f.t, heroX:f.actors[0].x}}")
                    assert opened["bossId"]==first["bossId"],opened
                    assert opened["mode"]==("極限" if first["mode"]=="extreme" else "weekly-standard"),opened
                    live_page.locator("#game").screenshot(path=str(capture_dir/(first["bossId"]+".png")))
                    dump(capture_dir/(first["bossId"]+".json"),opened)
                    live_page.close()
                    with LOCK:
                        SESSIONS.pop(live,None)
                    print("capture",first["bossId"],flush=True)
                return
            page.evaluate("window.requestAnimationFrame = () => 0")
            page.wait_for_timeout(450)
            used=set()
            if attempts.exists():
                for line in attempts.read_text(encoding="utf-8").splitlines():
                    old=json.loads(line)
                    if old.get("harnessHash")==fingerprint and old.get("build")==BUILD and old.get("maxTicks")==args.seconds*60:
                        used.add((old["bossId"],old["skill"],old["gear"],old["party"],old["seed"]))
            seeds=list(range(args.seed,args.seed+args.repeat_seeds))
            if args.seed_scheme=="mixed":
                seeds=[1+int.from_bytes(hashlib.sha256(f"maple-boss-benchmark:{index}".encode("ascii")).digest()[:8],"big")%2147483646 for index in seeds]
            for seed, case, skill, gear, party in itertools.product(seeds,cases, args.skill or SKILLS, args.gear or GEAR, args.party or PARTIES):
                if (case["bossId"],skill,gear,party,seed) in used or args.kind and args.kind!=case["kind"]:
                    continue
                if args.boss and case["bossId"] not in args.boss:
                    continue
                sid = page.evaluate("async () => (await (await fetch('/api/frame',{method:'POST',body:JSON.stringify({steps:0})})).json()).session")
                try:
                    settings = setup(sid, case, gear, party, seed, args.arm_companion,args.legacy_gear_sources)
                    row = page.evaluate(script, dict(**case, timingProfile=timing, collectMoths=args.collect_moths, eventTrace=args.event_trace, compactFrames=args.compact_frames, skill=skill, gear=gear, party=party, readMechanics=args.read_mechanics, seed=seed, sid=sid, maxTicks=args.seconds*60))
                    row.update(gearSources="explicit-role-legacy" if args.legacy_gear_sources else "ordinary-fields-v2",
                               collectMoths=args.collect_moths, seedScheme=args.seed_scheme,encoding="projection-v1" if args.compact_frames else "full-response",policy="mechanic-aware" if args.read_mechanics else "baseline",harnessHash=fingerprint,build=BUILD, mode=case["mode"],setup=settings, maxTicks=args.seconds*60, channel="headless-chrome-fetch-api-frame")
                    with attempts.open("a",encoding="utf-8") as f:
                        f.write(json.dumps(row, ensure_ascii=False)+"\n")
                    print(case["bossId"],skill,gear,party,row["outcome"],row["elapsedTicks"],flush=True)
                finally:
                    with LOCK:
                        SESSIONS.pop(sid, None)
        finally:
            browser.close()
            server.shutdown()


if __name__ == "__main__":
    main()
