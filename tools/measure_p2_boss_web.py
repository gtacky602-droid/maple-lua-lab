"""Measure Sol P2 conditions with real Chrome requests to an isolated Web lab."""

import argparse
import gzip
import hashlib
import json
import threading
from copy import deepcopy
from pathlib import Path

from measure_web_boss_combat import (
    BUILD,
    LEVELS,
    LOCK,
    SESSIONS,
    LabServer,
    Quiet,
    native,
    roster,
    sync_playwright,
)

# Values from beta-v1-9f4ba84e6978-seed20261210-r1000, not derived from Web output.
CASES = {
    "andrius": {
        "boss": "boss-29020101",
        "level": 24,
        "ally": "beidou",
        "mode": "story",
        "gear": "standard",
        "weapon": "SW02",
        "weaponQuest": "liyue-market-delivery",
        "upgrades": 5,
        "allyUpgrades": 0,
        "limit": 600,
        "heroItems": (44, 3, 4, 2),
        "allyItems": None,
        "expected": {
            "standard": [[132, 376], [3, 150], 900],
            "p2": [[126, 369], [75, 342], 145700],
        },
    },
    "beidou-hard": {
        "boss": "beidou",
        "level": 58,
        "ally": "ayaka",
        "mode": "hard",
        "gear": "ahead",
        "weapon": "SW03",
        "weaponQuest": "inazuma-moving-lantern",
        "upgrades": 10,
        "allyUpgrades": 5,
        "limit": 180,
        "heroItems": (84, 4, 16, 5),
        "allyItems": (78, 4, 4, 2),
        "expected": {
            "standard": [[1801, 6018], [399, 1711], 1250],
            "p2": [[570, 992], [235, 730], 500100],
        },
    },
    "tide-surveyor": {
        "boss": "original-tide-surveyor", "level": 30, "ally": "beidou", "mode": "story",
        "gear": "standard", "weapon": "SW02", "weaponQuest": "liyue-market-delivery",
        "upgrades": 5, "allyUpgrades": 0, "limit": 600, "heroItems": (50, 3, 4, 2),
        "allyItems": None,
        "expected": {"standard":[[138,465],[3,150],650], "p2":[[153,426],[93,390],233200]},
    },
}


class SurveyorFrame(Quiet):
    """Retain the bounds of the machine sprite the player sees on the Web canvas."""

    def send_json(self, status, result, ranking_cookie=None, *, frame=False):
        if frame and (result.get("weeklyBoss") or {}).get("id") == "original-tide-surveyor":
            if getattr(self.server, "surveyor_capture_dir", None):
                from render_surveyor_web_samples import save
                save(self.server.surveyor_capture_dir, result)
            tiles = [d for d in result["draws"] if d.get("source") == "tide-surveyor-source-v1.png"]
            if tiles:
                bounds = []
                for d in tiles:
                    anchor = d.get("anchorX", 0.5)
                    left = d["x"] - d["w"] * (1 - anchor if d.get("flip") else anchor)
                    bounds.append((left, left + d["w"]))
                result["weeklyBoss"] = {**result["weeklyBoss"], "visibleBounds":
                    [min(left for left, _ in bounds), max(right for _, right in bounds)]}
        super().send_json(status, result, ranking_cookie, frame=frame)


def equip(s, core, lua, owner, items):
    if not items:
        return
    ilvl, rarity, enhance, count = items
    s.active = owner
    subpairs = ["hp_crit", "atk_crit", "hp_crit", "atk_crit", "atk_crit"]
    for slot in range(1, count + 1):
        # Sol uses no set bonus for the two-piece rows. Use two different genuine sets.
        set_id = "gladiator" if count == 5 or slot == 1 else "troupe"
        settings = lua.table_from({"setId": set_id, "subpair": subpairs[slot - 1]})
        ident = s.inventory.nextId
        assert core.giveArtifact(s, slot, ilvl, rarity, settings)
        for _ in range(enhance // 4):
            core.action(s, f"artifact_upgrade:{ident}")
        core.action(s, f"artifact_equip:{ident}")
        item = s.inventory["items"][len(s.inventory["items"])]
        assert item.owner == owner and item.enhance == enhance and item.id == ident
    s.active = 1


def prepare(sid, case, entry, variant, seed):
    env = SESSIONS[sid]
    s, lua, core = env["state"], env["lua"], env["core"]
    core.action(s, "story_start")
    core.grantExp(
        s, LEVELS[case["level"] - 1]["maple_reference_total_exp_to_reach"], "quest"
    )
    assert s.progression.level == case["level"]
    s.mora = 5_000_000
    join = case["ally"] + "-join"
    for q in [join, case["weaponQuest"]]:
        s.story.quests[q] = lua.table_from(
            {"status": "complete", "cycles": 1, "count": 4}
        )
    core.action(s, "story_select_joined:" + join)
    assert s.companion == case["ally"], (s.companion, case["ally"])
    weapon = case["weapon"]
    core.action(s, "weapon_equip:traveler:" + weapon)
    for ident, n in [
        (weapon, case["upgrades"]),
        (core.equippedWeapon(s, case["ally"]), case["allyUpgrades"]),
    ]:
        for _ in range(n):
            core.action(s, "weapon_upgrade:" + ident)
        assert (s.weapons.upgrades[ident] or 0) == n
    assert core.equippedWeapon(s, "traveler") == weapon
    equip(s, core, lua, 1, case["heroItems"])
    equip(s, core, lua, 2, case["allyItems"])
    for actor in (s.actors[1], s.actors[2]):
        actor.hp = actor.maxhp
    if entry["kind"] == "stygian":
        core.enterStoryNode(s, "liyue-harbor")
        core.action(s, "story_accept:stygian-beidou-commission")
    core.enterStoryNode(s, entry["node"])
    if entry["kind"] == "stygian":
        if case.get("solo"):
            s.actors[2].hp=0
        core.action(s, "stygian_start:beidou:hard:troupe")
        if case.get("solo"):
            assert s.actors[2].hp==0 and s.active==1
        assert s.endgameRun.rules.id == "hard"
    f = core.frame(s, "sprite", "foreground")
    controller = f.weeklyBoss if entry["kind"] == "weekly" else f.endgameRun
    boss_hp = controller.hp if entry["kind"] == "weekly" else s.endgameRun.boss.hp
    stats = [[a.atk, a.maxhp] for a in [s.actors[1], s.actors[2]]]
    result = {
        "level": s.progression.level,
        "mode": case["mode"],
        "node": entry["node"],
        "companion": s.companion,
        "weapon": core.equippedWeapon(s, "traveler"),
        "allyWeapon": core.equippedWeapon(s, case["ally"]),
        "actors": stats,
        "bossHp": boss_hp,
        "weeklyDifficulty": controller.difficulty
        if entry["kind"] == "weekly"
        else None,
        "artifacts": native(s.inventory["items"]),
    }
    assert [*stats, boss_hp] == case["expected"][variant], (
        result,
        case["expected"][variant],
    )
    s.inventory.combatRng = seed
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game-root", type=Path, required=True)
    p.add_argument("--variant", choices=["standard", "p2"], required=True)
    p.add_argument("--boss", choices=CASES, required=True)
    p.add_argument("--skill", choices=["regular", "expert"], required=True)
    p.add_argument("--seeds", type=int, default=30)
    p.add_argument("--seed-start", type=int, default=0)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--inspect", action="store_true")
    p.add_argument("--surveyor-probe", action="store_true",
                   help="Move from visible column outlines and clear the controlled actor's mark")
    p.add_argument("--surveyor-counter", action="store_true",
                   help="Use ready attacks while standing safely outside the measured column")
    p.add_argument("--surveyor-column-cue", action="store_true",
                   help="Use the delayed amber column and normal dodge key for TS01 / TS02")
    p.add_argument("--surveyor-pulse-cue", action="store_true",
                   help="Time one ordinary jump from the first visible wide floor outline")
    p.add_argument("--surveyor-pendulum-cue", action="store_true",
                   help="Hold a safe side of the two displayed TS05 pendulum strikes")
    p.add_argument("--surveyor-vary-reaction", action="store_true",
                   help="Sample a 15, 18, 21 or 24 tick reaction for each visible cast")
    p.add_argument("--surveyor-reaction", type=int, choices=[0, 15, 18, 21, 24],
                   help="Plan from the latest screen observation old enough for this reaction, in ticks")
    p.add_argument("--surveyor-lag", type=int, choices=[0, 15, 30], default=0,
                   help="Delay delivery of each held key or one-shot input by this many ticks")
    p.add_argument("--capture-surveyor", type=Path, help="Retain the three actual sprite frames for canvas replay")
    p.add_argument("--proposed-values", type=Path,
                   help="Sol's original proposed-values.json, needed for the separate surveyor experiment")
    p.add_argument(
        "--yield-file",
        type=Path,
        help="Stop after a completed trial while the PC is busy",
    )
    p.add_argument(
        "--with-ui", action="store_true", help="Use the full UI for a parity replay"
    )
    p.add_argument(
        "--beidou-probe",
        choices=["stock", "wait-walk", "bait-jump"],
        help="Separate cue/input witness; never pool these seeds with the benchmark",
    )
    p.add_argument("--surveyor-damage-scale", type=float,
                   help="Override the outgoing Surveyor damage multiplier in an opt-in P2 trial")
    p.add_argument(
        "--diagnostic-hp",
        type=int,
        help="Test a single boss HP value with the selected input policy in this process",
    )
    p.add_argument(
        "--wolf-probe",
        action="store_true",
        help="Follow the observed pose and locked ice segment; P2 data stay unchanged",
    )
    p.add_argument("--beidou-visible",type=int,choices=[15,18,21,24],metavar="REACTION_TICKS")
    p.add_argument("--beidou-lag",type=int,choices=[0,15,30],default=0)
    p.add_argument("--beidou-solo",action="store_true")
    p.add_argument("--beidou-escape",choices=["walk","dash","dash-jump"],default="walk")
    args = p.parse_args()
    if args.beidou_visible is not None:
        if args.boss!="beidou-hard" or args.variant!="p2" or args.beidou_probe or args.skill!="expert":
            p.error("--beidou-visible requires expert P2 Beidou, with this controller only")
    elif args.beidou_lag or args.beidou_solo or args.beidou_escape!="walk":
        p.error("--beidou-lag and --beidou-solo require --beidou-visible")
    if args.surveyor_counter and not args.surveyor_probe:
        p.error("--surveyor-counter requires --surveyor-probe")
    timed_surveyor = args.surveyor_reaction is not None or args.surveyor_lag != 0 or args.surveyor_vary_reaction
    if args.surveyor_vary_reaction and (args.surveyor_reaction is not None or not args.surveyor_column_cue):
        p.error("per-cast timing requires the column policy and replaces a fixed reaction")
    if args.surveyor_pulse_cue and not timed_surveyor:
        p.error("--surveyor-pulse-cue needs a reaction or delivery delay")
    if args.surveyor_pendulum_cue and not args.surveyor_column_cue:
        p.error("--surveyor-pendulum-cue requires the matched column and pulse policy")
    if args.surveyor_column_cue and not args.surveyor_pulse_cue:
        p.error("--surveyor-column-cue requires --surveyor-pulse-cue for the paired comparison")
    if timed_surveyor and not args.surveyor_counter:
        p.error("Surveyor reaction/lag requires --surveyor-counter")
    if args.capture_surveyor and not args.surveyor_probe:
        p.error("--capture-surveyor requires --surveyor-probe")
    assert BUILD == "37dd35fd0c45cc352426ae9fc2fd3c92d741308a", (
        "P2 game revision",
        BUILD,
    )
    case = deepcopy(CASES[args.boss])
    if args.surveyor_damage_scale is not None and not (
        args.boss == "tide-surveyor" and args.variant == "p2" and args.surveyor_vary_reaction
        and args.diagnostic_hp and 0 < args.surveyor_damage_scale <= 3
    ):
        p.error("--surveyor-damage-scale needs the per-cast Surveyor P2 HP test and a value in (0,3]")
    if args.boss == "tide-surveyor":
        if args.proposed_values is None:
            p.error("--boss tide-surveyor requires --proposed-values")
        import p2_web_trial
        proposal_raw = args.proposed_values.read_bytes()
        proposed = json.loads(proposal_raw)
        assert proposed['evidence_run_id'] == 'beta-v1-9f4ba84e6978-seed20261210-r1000'
        surveyor, = (r for r in proposed['weekly_bosses'] if r['id']==case['boss'])
        five_site_proposals = p2_web_trial.read_proposals

        def surveyor_trial(root):
            rows = five_site_proposals(root)
            rows["weekly"] = surveyor
            return rows

        p2_web_trial.read_proposals = surveyor_trial
    if args.diagnostic_hp is not None:
        if args.variant != "p2":
            p.error("--diagnostic-hp requires --variant p2")
        if args.boss == "tide-surveyor" and args.surveyor_counter:
            section, source_id = "weekly", case["boss"]
        elif args.boss == "beidou-hard" and (args.beidou_probe == "wait-walk" or args.beidou_visible is not None):
            section, source_id = "stygian", "beidou:hard"
        else:
            p.error("--diagnostic-hp requires the Surveyor counter or Beidou wait-walk policy")
        parent_hp = case["expected"]["p2"][-1]
        assert 0 < args.diagnostic_hp <= parent_hp
        import p2_web_trial

        read_source = p2_web_trial.read_proposals

        def trial_row(root):
            rows = deepcopy(read_source(root))
            assert (rows[section]["id"], rows[section]["P2"]["hp"]) == (source_id, parent_hp)
            rows[section]["P2"]["hp"] = args.diagnostic_hp
            if args.surveyor_damage_scale is not None:
                assert rows[section]["P2"]["damage_scale"] == 2.94
                rows[section]["P2"]["damage_scale"] = args.surveyor_damage_scale
            return rows

        p2_web_trial.read_proposals = trial_row
        case["expected"]["p2"][-1] = args.diagnostic_hp
    entry = next(b for b in roster() if b["bossId"] == case["boss"])
    sources = [
        "artifacts.lua",
        "p2-web-combat.lua",
        "p2_web_trial.py",
        "runtime.py",
        "server.py",
        "evidence/p2-web-five/proposals.json",
    ]
    fingerprints = {
        name: hashlib.sha256((args.game_root / name).read_bytes()).hexdigest()
        for name in sources
    }
    if args.boss=="tide-surveyor":
        fingerprints['model/proposed-values.json'] = hashlib.sha256(proposal_raw).hexdigest()
    script = (Path(__file__).with_name("web_boss_driver.js")).read_text(encoding="utf8")
    if args.surveyor_probe:
        if args.boss != "tide-surveyor":
            p.error("--surveyor-probe requires --boss tide-surveyor")
        policy = Path(__file__).with_name("p2_surveyor_movement.js").read_text(encoding="utf8")
        anchor = "  function plan(f, boss, a){"
        assert script.count(anchor) == 1
        script = script.replace(anchor, policy + "\n" + anchor)
        anchor = "    const x = critical?.x ?? b.x ?? boss.x ?? previous?.x;"
        assert script.count(anchor) == 1
        script = script.replace(anchor, """
    const extent = boss.visibleBounds;
    const x = extent ? (extent[0] + extent[1])/2 : targetX;
    if (!Number.isFinite(x)) {input={};return;}
""")
        anchor = "    const dx = dest - a.x;"
        assert script.count(anchor) == 1
        script = script.replace(anchor, """
    const survey = surveyorMovement(boss,a,dest);
    dest = survey.goal;
    if (survey.jump) actions.push("jump");
    const objective = [boss.move ?? "ready",survey.hint,Math.round(dest)].join("/");
    if (objective !== lastObjective || survey.jump) {
      mechanicInputs.push({tick:elapsedTicks,card:boss.move,cardTick:boss.tick,
        hint:survey.hint,to:dest,from:a.x,y:a.y,actor:a.id,ground:a.ground??null,
        body:extent,jump:survey.jump,mark:boss.marks?.[String(a.id)] ?? 0});
      lastObjective = objective;
    }
    if (survey.hint !== "attack" && survey.hint !== "cleanse") {
      input = {left:dest<a.x-12, right:dest>a.x+12, jump:Boolean(survey.hold)};
      return;
    }
""" + anchor)
        if args.surveyor_counter:
            marker = '    if (survey.hint !== "attack" && survey.hint !== "cleanse") {'
            assert script.count(marker) == 1
            script = script.replace(marker, """
    const away = Math.abs(targetX-a.x);
    const winding = survey.hint === "jump-low-pulse";
    if (!winding && (survey.hint === "wait-outside-column" || survey.hint === "attack")) {
      const wait = survey.hint === "wait-outside-column";
      const facing = (targetX-a.x)*a.dir >= -5;
      input = {attack:facing && away<=125,
        left:!wait && (dest<a.x-18 || (away<125 && !facing && targetX<a.x)),
        right:!wait && (dest>a.x+18 || (away<125 && !facing && targetX>a.x))};
      if ((a.cd?.skill2 ?? 0)<=0 && away<=350 && facing) actions.push("skill2");
      else if ((a.cd?.skill1 ?? 0)<=0 && away<=160 && facing) actions.push("skill1");
      else if ((a.cd?.light ?? 0)<=0 && a.id===1 && facing) actions.push("light");
      return;
    }
""" + marker)
    if timed_surveyor:
        # All configured reaction and input delays are multiples of three ticks.
        # Keep the same observation interval in every delayed run, including lag zero.
        step = "Math.min(timingProfile ? 3 : 6,maxTicks-elapsedTicks)"
        assert script.count(step) == 1
        script = script.replace(step, "Math.min(3,maxTicks-elapsedTicks)")
        marker = "  let nextDecisionTick = 0;"
        script = script.replace(marker, "  const screens = []; const visualSamples = [];\n" + marker)
        hook = "    if (decisionTicks) {\n      if (elapsedTicks >= nextDecisionTick) {"
        assert script.count(hook) == 1
        script = script.replace(hook, """
    screens.push({tick:elapsedTicks, frame:f, view:v});
    while (screens.length > 1 && screens[1].tick <= elapsedTicks - reaction) screens.shift();
""" + hook)
        call = """        const controlled = a.hp<=0 && ally.hp>0 ? ally : a;
        plan(f,v,controlled);"""
        assert script.count(call) == 1
        script = script.replace(call, """
        const seen = screens[0];
        if (seen.tick <= elapsedTicks - reaction) {
          const [hero,partner] = seen.frame.actors;
          const controlled = hero.hp <= 0 && partner.hp > 0 ? partner : hero;
          const prev = lastObjective;
          plan(seen.frame,seen.view,controlled);
          if (prev !== lastObjective || !visualSamples.length) {
            visualSamples.push([seen.tick,elapsedTicks,elapsedTicks+lag,seen.view.move ?? null,lastObjective]);
          }
        } else { input={}; actions=[]; }""")
        result = "return {bossId,kind,skill,gear,party,seed,elapsedTicks,outcome,"
        assert script.count(result) == 1
        script = script.replace(result, "return {visualSamples,reaction,lag,bossId,kind,skill,gear,party,seed,elapsedTicks,outcome,")
        if args.surveyor_pulse_cue:
            cue = Path(__file__).with_name("p2_surveyor_pulse.js").read_text(encoding="utf8")
            marker = "    if(timingProfile && bossId===\"xbalanque\"){"
            assert script.count(marker) == 1
            script = script.replace(marker, cue + "\n" + marker)
            script = script.replace("const screens = [];", "let pulseCue=null; const pulseLog=[]; const screens=[];")
            script = script.replace("return {visualSamples,reaction,lag", "return {pulseLog,visualSamples,reaction,lag")
        if args.surveyor_column_cue:
            column = Path(__file__).with_name("p2_surveyor_column.js").read_text(encoding="utf8")
            marker = '    if(timingProfile && bossId==="xbalanque"){'
            assert script.count(marker) == 1
            script = script.replace(marker, column + "\n" + marker)
            marker = "  let nextDecisionTick = 0;"
            assert script.count(marker) == 1
            script = script.replace(marker, "  let columnCue=null; const columnLog=[];\n" + marker)
            script = script.replace("return {pulseLog,visualSamples", "return {columnLog,pulseLog,visualSamples")
        if args.surveyor_pendulum_cue:
            pendulum = Path(__file__).with_name("p2_surveyor_pendulum.js").read_text(encoding="utf8")
            marker = '    if(timingProfile && bossId==="xbalanque"){'
            assert script.count(marker) == 1
            script = script.replace(marker, pendulum + "\n" + marker)
            script = script.replace("  let columnCue=null;", "  let swingPlan=null; const swingLog=[]; let columnCue=null;")
            script = script.replace("return {columnLog,pulseLog", "return {swingLog,columnLog,pulseLog")
        if args.surveyor_vary_reaction:
            from p2_surveyor_varied_reaction import varied_reaction
            script = varied_reaction(script, cue)
        transport = Path(__file__).with_name("andrius_delay_transport.js").read_text(encoding="utf-8-sig")
        script = (f"async opts=>{{const lag={args.surveyor_lag},reaction={args.surveyor_reaction or 0};"
                  + transport + ";const result=await (" + script
                  + ")(opts);return {...result,deliveries,deliveredActions};}")
    if args.wolf_probe:
        assert args.boss == "andrius" and args.variant == "p2"
        wolf = (
            Path(__file__)
            .with_name("p2_wolf_motion_policy.js")
            .read_text(encoding="utf8")
        )
        marker = "  let nextDecisionTick = 0;"
        assert script.count(marker) == 1
        script = script.replace(
            marker,
            "  const wolfProbe=" + wolf + ";let wolfCue=null,wolfSeen=0;\n" + marker,
        )
        marker = "    phase=nextPhase;move=current;"
        assert script.count(marker) == 1
        script = script.replace(
            marker,
            "    if(wolfCue!==v.move){wolfCue=v.move;wolfSeen=elapsedTicks;}\n"
            + marker,
        )
        marker = '    if (readMechanics && bossId==="ronova") {'
        assert script.count(marker) == 1
        script = script.replace(
            marker,
            "    const plan=wolfProbe({boss,actor:a,interval:decisionTicks,tick:elapsedTicks,firstSeen:wolfSeen});if(plan){input=plan.input;actions=plan.actions;return;}\n"
            + marker,
        )
    handler=SurveyorFrame if args.surveyor_probe else Quiet
    if args.beidou_visible is not None:
        from p2_beidou_visible import BeidouFrame,human_driver
        handler=BeidouFrame
        script=human_driver(script,args.beidou_visible,args.beidou_lag,args.beidou_escape)
        fingerprints["policy/p2_beidou_visible.py"]=hashlib.sha256(Path(__file__).with_name("p2_beidou_visible.py").read_bytes()).hexdigest()
        fingerprints["diagnostic/beidou-party"]="solo" if args.beidou_solo else case["ally"]
        case["solo"]=args.beidou_solo
    if args.beidou_probe:
        assert args.boss == "beidou-hard"

        def inject(anchor, replacement):
            nonlocal script
            assert script.count(anchor) == 1, anchor
            script = script.replace(anchor, replacement)

        controller = (
            Path(__file__).with_name("p2_beidou_probe.js").read_text(encoding="utf8")
        )
        inject(
            "  let nextDecisionTick = 0;",
            "  let firstSeen=0,cueKey=null; const beidouSamples=[]; const probe="
            + controller
            + ";\n  let nextDecisionTick = 0;",
        )
        anchor = '    if (readMechanics && bossId==="ronova") {'
        extra = """    const proposal=probe({mode:MODE,phase:boss.phase,area:boss.area,card:boss.card,actor:a,
      tick:boss.tick,firstSeen,elapsed:elapsedTicks,arena:{left:58,right:902},impact:{wake:75,sweep:75,quiet:88}});
    if (proposal) {input=proposal.input;actions=proposal.actions;return;}
"""
        inject(anchor, extra.replace("MODE", json.dumps(args.beidou_probe)) + anchor)
        anchor = "    phase=nextPhase;move=current;"
        inject(
            anchor,
            """    if (nextPhase==='tell' && (phase!=='tell' || move!==current)) {firstSeen=elapsedTicks;cueKey=current;}
    if (!['tell','strike'].includes(nextPhase)) cueKey=null;
    if (elapsedTicks<=1800 || events.some(e=>e.kind==='hurt')) {
      beidouSamples.push({tick:elapsedTicks,phase:nextPhase,card:current,moveTick:v.tick,
        firstSeen:cueKey?firstSeen:null,area:v.area,bossX:f.boss?.x,actors:f.actors.map(x=>[x.x,x.y,x.dir,x.hp]),
        input,actions,events:events.filter(e=>e.kind==='hurt' || e.kind==='return' || e.kind.startsWith('stygian:beidou:'))});
    }
"""
            + anchor,
        )
        inject(
            "      return {bossId,kind,skill,gear,party,seed,elapsedTicks,outcome,",
            "      return {beidouSamples,bossId,kind,skill,gear,party,seed,elapsedTicks,outcome,",
        )
    if args.diagnostic_hp is not None:
        key = "diagnostic/beidou-hp" if args.boss == "beidou-hard" else "diagnostic/surveyor-hp"
        fingerprints[key] = str(args.diagnostic_hp)
    if args.surveyor_damage_scale is not None:
        fingerprints["diagnostic/surveyor-damage-scale"] = str(args.surveyor_damage_scale)
    fingerprints["policy/web_boss_driver.js"] = hashlib.sha256(
        script.encode()
    ).hexdigest()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    completed = set()
    if args.out.exists():
        with gzip.open(args.out, "rt", encoding="utf8") as stream:
            for line in stream:
                row = json.loads(line)
                assert (
                    row["variant"] == args.variant
                    and row["boss"] == args.boss
                    and row["skill"] == args.skill
                    and row["gameBuild"] == BUILD
                    and row["sources"] == fingerprints
                )
                completed.add(row["seed"])
    with (
        LabServer(
            ("127.0.0.1", 0),
            handler,
            daily_path=":memory:",
            ranking_path=":memory:",
            p2_trial=args.variant == "p2",
        ) as host,
        sync_playwright() as pw,
    ):
        host.surveyor_capture_dir = args.capture_surveyor
        threading.Thread(target=host.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(
            channel="chrome", headless=True, args=["--disable-gpu"]
        )
        try:
            page = browser.new_page()
            origin = f"http://127.0.0.1:{host.server_port}"
            if args.with_ui:
                page.goto(origin + "/")
                page.wait_for_function("window.lab?.frame")
                page.evaluate("window.requestAnimationFrame = () => 0")
                page.wait_for_timeout(450)
            else:
                # The server still computes and renders every Lua frame. Skip loading
                # the client sprite atlas when the controller reads only API results.
                page.route(
                    "**/__input_controller__",
                    lambda route: route.fulfill(
                        status=200,
                        content_type="text/html",
                        body="<!doctype html><title>P2 input controller</title>",
                    ),
                )
                page.goto(origin + "/__input_controller__")
            for i in range(args.seed_start, args.seed_start + args.seeds):
                seed = (
                    1
                    + int.from_bytes(
                        hashlib.sha256(
                            f"maple-boss-benchmark:{7244183 + i}".encode("ascii")
                        ).digest()[:8],
                        "big",
                    )
                    % 2147483646
                )
                if args.yield_file and args.yield_file.exists():
                    return
                if seed in completed:
                    continue
                sid = page.evaluate(
                    "async()=> (await(await fetch('/api/frame',{method:'POST',body:JSON.stringify({steps:0})})).json()).session"
                )
                try:
                    with LOCK:
                        receipt = prepare(sid, case, entry, args.variant, seed)
                    if args.inspect:
                        print(json.dumps(receipt, ensure_ascii=False), flush=True)
                        return
                    opts = dict(
                        **entry,
                        skill=args.skill,
                        gear=case["gear"],
                        party="solo" if case.get("solo") else case["ally"],
                        seed=seed,
                        sid=sid,
                        maxTicks=case["limit"] * 60,
                        decisionTicks=21 if args.skill == "regular" else 12,
                        eventTrace=True,
                        readMechanics=True,
                        collectMoths=True,
                        compactFrames=True,
                    )
                    result = page.evaluate(script, opts)
                    record = {
                        "gameBuild": BUILD,
                        "fullUiChrome": args.with_ui,
                        "sources": fingerprints,
                        "variant": args.variant,
                        "boss": args.boss,
                        "skill": args.skill,
                        "seed": seed,
                        "setup": receipt,
                        "result": result,
                    }
                    with gzip.open(args.out, "at", encoding="utf8") as stream:
                        stream.write(
                            json.dumps(
                                record, ensure_ascii=False, separators=(",", ":")
                            )
                            + "\n"
                        )
                    print(
                        i,
                        args.boss,
                        args.skill,
                        result["outcome"],
                        result["elapsedTicks"] / 60,
                        flush=True,
                    )
                finally:
                    with LOCK:
                        SESSIONS.pop(sid, None)
        finally:
            browser.close()
            host.shutdown()


if __name__ == "__main__":
    main()
