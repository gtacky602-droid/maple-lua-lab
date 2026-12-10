"""Calibrate the Mondstadt chapter encounter using the real opt-in Web Lua VM."""

import argparse
import json
import random
import sys
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

BOSS = "mond-watchtower-1"
QUEST = "mond-watchtower-clear"
NODE = "mond-watchtower"
PRESETS = {"beginner": (0.60, 0.22, 0.35), "average": (0.35, 0.10, 0.15)}
SEEDS = (1973, 3911, 9043, 12143, 18493)


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


def setup(core, lua, earned, seed, tier, party, native, expected_chief=(86600, 67)):
    data = deepcopy(earned)
    # The earned Lv16 save had completed this boss. Reopen just its objective
    # to replay the original encounter, with all five original placements.
    data["story"]["quests"][QUEST] = {"status": "active", "count": 0, "cycles": 0}
    data["inventory"]["combatRng"] = seed
    s = core.restore(lua.table_from(data, recursive=True), 16)
    assert s.story.node == "mond-town" and s.progression.level == 16
    for _ in range(tier):
        core.action(s, "weapon_upgrade:SW01")
    assert ((s.weapons and s.weapons.upgrades.SW01) or 0) == tier
    core.enterStoryNode(s, NODE)
    for a in s.actors.values():
        core.healActor(s, a, a.maxhp)
    if party == "solo":
        s.actors[2].hp = 0
    boss = next(e for e in s.enemies.values() if e.spawnId == BOSS)
    assert (boss.maxhp, boss.contactDamage) == expected_chief and boss.y == 480
    return s, boss


def trial(
    core,
    lua,
    earned,
    seed,
    tier,
    party,
    skill,
    native,
    position,
    opening=None,
    potions=None,
    expected_chief=(86600, 67),
):
    s, boss = setup(core, lua, earned, seed, tier, party, native, expected_chief)
    metrics = lua.table_from(
        {
            "releases": 0,
            "travelerAlive": 0,
            "travelerWithin": 0,
            "combatFrames": 0,
            "inRangeFrames": 0,
        }
    )
    s.chapterContactAudit = lua.table_from({"enemy": boss, "metrics": metrics})
    h = s.actors[1]
    stats = [[a.atk, a.hp, a.maxhp] for a in s.actors.values()]
    rng = random.Random(seed)
    reaction, lapse, idle = PRESETS[skill]
    buttons = {
        (d, attack): lua.table_from({"left": d < 0, "right": d > 0, "attack": attack})
        for d in (-1, 0, 1)
        for attack in (False, True)
    }
    damage = Counter()
    incoming = Counter()
    key_counts = Counter()
    seen = 0
    cue_at = None
    dodges = 0
    cue_checks = 0
    first_cue = None
    lowest = [a.hp for a in s.actors.values()]
    next_decision = 0
    traces = []
    attack = True
    resume_attack = 0
    retreat_cues = 0
    retreat_ticks = 0
    if opening:
        s.p2OpeningHp = lua.table_from(
            {"loss": [0, 0], "ko": [False, False]}, recursive=True
        )
    for tick in range(36000):
        observe = opening and tick < 2700
        if observe:
            opening.before(tick, s, boss)
        elif opening and tick == 2700:
            s.p2OpeningHp = None
        h = s.actors[s.active]
        if tick >= next_decision:
            if potions:
                potions(tick, s)
            next_decision = tick + 12
            attack = rng.random() >= idle
            if attack and abs(boss.x - h.x) < 145:
                for k in ("skill2", "skill1"):
                    if (h.cd[k] or 0) <= 0:
                        core.action(s, k)
                        key_counts[k] += 1
        if boss.warning and boss.warning > 0:
            if cue_at is None:
                if first_cue is None:
                    frame = core.frame(s)
                    assert any(
                        d.kind == "text"
                        and d.text == "!"
                        and abs(d.x - (boss.x - frame.camera)) < 2
                        for d in frame.draws.values()
                    )
                    first_cue = tick
                cue_checks += 1
                cue_at = (
                    tick + round(max(0.1, rng.gauss(reaction, 0.25)) * 60)
                    if rng.random() >= lapse
                    else 999999
                )
        else:
            cue_at = None
        if position == "retreat":
            response_active = cue_at is not None and tick >= cue_at
            if tick == cue_at:
                retreat_cues += 1
            retreat_ticks += int(response_active)
            side = -1 if h.x <= boss.x else 1
            target_x = boss.x + side * (90 if response_active else 42)
        else:
            target_x = boss.x if position == "close" else 720
        direction = 0 if abs(target_x - h.x) < 3 else (1 if target_x > h.x else -1)
        if tick == cue_at and position != "retreat":
            core.action(s, "dodge")
            dodges += 1
            resume_attack = tick + 20
        core.step(
            s, 1 / 60, buttons[(direction if tick >= resume_attack else 0, attack)]
        )
        new = []
        if s.seq > seen:
            for i in range(len(s.events), 0, -1):
                ev = s.events[i]
                if ev.seq <= seen:
                    break
                new.append(ev)
            seen = s.seq
            for ev in reversed(new):
                if ev.kind == "hit" and ev.target == boss.id:
                    key = f"{int(ev.actor)}/{ev.skill or 'unknown'}"
                    damage[key] += ev.value
                if ev.kind == "hurt":
                    source = BOSS if ev.target == boss.id else str(ev.target)
                    incoming[f"{int(ev.actor)}/{source}"] += ev.value
                    if len(traces) < 5:
                        traces.append([tick, ev.actor, source, ev.value])
        if observe:
            opening.after(tick, s, boss, reversed(new))
        lowest = [min(lowest[i], s.actors[i + 1].hp) for i in (0, 1)]
        if boss.hp <= 0 or s.story.quests[QUEST].count >= 1:
            result = "win"
            break
        if (
            s.returns
            or s.story.node != NODE
            or not s.actors[1].hp
            and not s.actors[2].hp
        ):
            result = "wipe"
            break
    else:
        result = "timeout"
    return {
        "contact": native(metrics),
        **(
            {"retreatCues": retreat_cues, "retreatTicks": retreat_ticks}
            if position == "retreat"
            else {}
        ),
        "seed": seed,
        "skill": skill,
        "position": position,
        "weaponTier": tier,
        "party": party,
        "startingStats": stats,
        "result": result,
        "seconds": round((tick + 1) / 60, 3),
        "bossHp": boss.hp,
        "active": s.active,
        "partyHp": [a.hp for a in s.actors.values()],
        "lowestHp": lowest,
        "damageToBoss": dict(damage),
        "receivedDamage": dict(incoming),
        "firstHits": traces,
        "visibleWarnings": cue_checks,
        "firstWarningTick": first_cue,
        "dodgePresses": dodges,
        "skillPresses": dict(key_counts),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("experiment", type=Path)
    ap.add_argument("save", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--seeds", type=int, default=5)
    a = ap.parse_args()
    sys.path.insert(0, str(a.experiment.resolve()))
    from runtime import native, runtime

    source = a.save.read_bytes()
    earned = json.loads(source)
    lua, core = runtime(p2_trial=True)
    observer = Path(__file__).with_name("observe_chapter_contact.lua")
    lua.execute(observer.read_text(encoding="utf-8-sig"))(core)
    rows = []
    for seed in SEEDS[: a.seeds]:
        for skill in PRESETS:
            for party in ("duo", "solo"):
                for tier in (0, 4):
                    for position in ("close", "floor720"):
                        row = trial(
                            core,
                            lua,
                            earned,
                            seed,
                            tier,
                            party,
                            skill,
                            native,
                            position,
                        )
                        rows.append(row)
                        print(
                            seed,
                            skill,
                            party,
                            tier,
                            position,
                            row["result"],
                            row["seconds"],
                            row["bossHp"],
                            flush=True,
                        )
        write(
            a.output,
            {
                "encounter": BOSS,
                "sourceSaveSha256": sha256(source).hexdigest(),
                "seedList": SEEDS[: a.seeds],
                "potionUsage": 0,
                "rows": rows,
            },
        )


if __name__ == "__main__":
    main()
