"""Fit a phase-one controller correction, then evaluate untouched seeds with Sol's event model."""

import argparse
import gzip
import hashlib
import inspect
import itertools
import json
import statistics
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

WOLF = "boss-29020101"
# First contact ticks of the five original P1 harm windows (weekly-andrius.lua).
TIMES = {"WA01": 60, "WA02": 72, "WA03": 108, "WA04": 84, "WA05": 84}


def load(path):
    return json.loads(path.read_bytes())


def fit_contacts(rows):
    # Use only the first 30 seconds per training seed, and actual source-tagged
    # hits. Include misses by counting completed attack opportunities with no hit.
    counts = defaultdict(Counter)
    passive_hits = 0
    for r in rows:
        begins = [
            (tick / 60, move) for tick, move, phase in r["phases"] if move in TIMES
        ]
        hurts = r["hurtEvents"]
        for (start, move), (end, _) in itertools.pairwise(begins):
            at = start + TIMES[move] / 60 - 0.1
            if at > 30:
                continue
            active = (
                1
                if sum(h["amount"] for h in hurts if h["actor"] == 1 and h["t"] < start)
                < 369
                else 2
            )
            c = counts[(active, move)]
            c["attempts"] += 1
            seen = [
                h
                for h in hurts
                if start <= h["t"] < min(end, 30) and h["sourceSkill"] == move
            ]
            passive_hits += sum(h["actor"] != active for h in seen)
            hits = [h for h in seen if h["actor"] == active]
            assert len(hits) <= 1
            if hits:
                c["hits"] += 1
                c["hp"] += hits[0]["amount"]
    assert passive_hits == 0
    table = {}
    for actor in (1, 2):
        pooled = sum((c for (a, _), c in counts.items() if a == actor), Counter())
        for key in TIMES:
            cell = counts[(actor, key)]
            base = cell if cell["attempts"] else pooled
            table[f"{actor}/{key}"] = {
                "n": cell["attempts"],
                "hits": cell["hits"],
                "chance": base["hits"] / base["attempts"],
                "fallback": not bool(cell["attempts"]),
                "conditionalDamage": cell["hp"] / cell["hits"]
                if cell["hits"]
                else None,
            }
    return table


def instrument(sim):
    code = inspect.getsource(sim.fight)

    def replace(old, new):
        nonlocal code
        assert code.count(old) == 1, old
        code = code.replace(old, new)

    replace("    hp = enemy['hp']", "    output = [0.,0.]\n    hp = enemy['hp']")
    replace(
        "            hp -= critical if (actor.crit and rnd() < actor.crit) else plain",
        """            damage = critical if (actor.crit and rnd() < actor.crit) else plain
            owner = actors.index(actor)
            damage *= enemy.get('actorScale',[1.,1.])[owner]
            output[owner] += damage
            hp -= damage""",
    )
    replace(
        "                            hp -= skill[7] * skill[3]",
        """                            damage=skill[7]*skill[3]*enemy.get('actorScale',[1.,1.])[1]
                            output[1]+=damage
                            hp-=damage""",
    )
    replace(
        "            if not (tier['lapse'] and rnd() < tier['lapse']):",
        """            observed = enemy.get('observedRisk',{}).get(f'{active+1}/{move_id}')
            if observed is not None:
                avoided = rnd() >= observed['chance']
            elif not (tier['lapse'] and rnd() < tier['lapse']):""",
    )
    replace(
        "            hits_taken += 1",
        "            if observed and observed['conditionalDamage'] is not None: taken=observed['conditionalDamage']\n            hits_taken += 1",
    )
    replace(
        "    return {'win': won",
        "    return {'output': output,'remainingBossHp':max(0,hp),'win': won",
    )
    ns = dict(vars(sim))
    exec(code, ns)  # noqa: S102 -- SHA-bound Sol source with exact replacement checks.
    return ns["fight"]


def stats(rows):
    wins = [r["time"] for r in rows if r["win"]]
    return {
        "n": len(rows),
        "wins": len(wins),
        "winsMeanSeconds": statistics.mean(wins) if wins else None,
        "meanEndSeconds": statistics.mean(r["time"] for r in rows),
        "meanRemainingBossHp": statistics.mean(r["remainingBossHp"] for r in rows),
    }


def main():
    ap = argparse.ArgumentParser()
    for x in ("sol", "game", "formal", "probe", "out"):
        ap.add_argument(x, type=Path)
    a = ap.parse_args()
    sys.path.insert(0, str(a.sol.resolve()))
    digest = hashlib.sha256(
        (a.sol / "simulate.py").read_text(encoding="utf8").encode()
    ).hexdigest()
    assert digest == "e8fbc2291b34e26c86378f364cdc8a200c2c4c48c0c8c7ef73470352a80b814f"
    import simulate as sol

    rules = load(a.sol / "results.json")["p2_rules"]
    spec = next(
        r
        for r in load(a.game / "content/weekly-boss-spawns.json")["weeklyBosses"]
        if r["id"] == WOLF
    )
    subject = next(r for r in sol.FX["weekly_bosses"] if r["id"] == WOLF)
    prop = next(
        r["P2"]
        for r in load(a.sol / "proposed-values.json")["weekly_bosses"]
        if r["id"] == WOLF
    )
    base = sol.boss_enemy(
        subject,
        {
            "hp": prop["hp"],
            "damage_scale": prop["damage_scale"],
            "hit_cap": prop["per_hit_cap"],
        },
    )
    party = sol.party_for(24, "standard", "duo", rules)
    assert [(a["atk"], a["maxhp"]) for a in party] == [(126, 369), (75, 342)]
    fight = instrument(sol)
    out = {
        "level": 24,
        "sourceRotation": spec["opening"],
        "sourceResist": spec["resist"],
        "sourceWolfHp": base["hp"],
        "policies": {},
    }
    for skill, tier_name in (("regular", "average"), ("expert", "skilled")):
        with gzip.open(
            a.formal / f"p2-andrius-{skill}.jsonl.gz", "rt", encoding="utf8"
        ) as fh:
            records = [json.loads(l)["result"] for l in fh]
        assert len(records) == 30 and len({r["seed"] for r in records}) == 30
        train = records[:20]
        test = records[20:]
        probe = load(a.probe / f"{skill}-0-3.json")
        assert [r["seed"] for r in probe] == [r["seed"] for r in train[:3]]
        moves = [m for p in probe for m in p["sensors"]["moves"].values()]
        target_rate = sum(m.get("targetable", 0) for m in moves) / sum(
            m["frames"] for m in moves
        )
        assert target_rate == 1
        tier = sol.A["skill_tiers"][tier_name]
        example = fight(train[0]["seed"], party, base, tier)
        compare = sol.fight(train[0]["seed"], party, base, tier)
        assert {k: example[k] for k in compare} == compare
        enemy = deepcopy(base)
        enemy.update(rotation=spec["opening"], uptime=target_rate)
        for m in enemy["moves"]:
            if m["id"] in TIMES:
                m["impacts"][0]["at"] = TIMES[m["id"]] / 60
        risk = fit_contacts(train)
        fitted = deepcopy(enemy)
        fitted["observedRisk"] = risk
        # No off-target ally lost HP in the fitting prefix. Sol's fixed splash
        # chance is zero only for this controller correction.
        saved = sol.A["companion_splash"]["beidou"]

        def runs(e, rows, cap=600, tier=tier):
            return [fight(r["seed"], party, e, tier, cap=cap) for r in rows]

        uncal = runs(base, test)
        physical = runs(enemy, test)
        try:
            sol.A["companion_splash"]["beidou"] = 0
            predicted = runs(fitted, train, 15)
            source = [
                sum(
                    d["amount"]
                    for r in train
                    for d in r["damageEvents"]
                    if d["actor"] == k and d["at"] <= 15 and d["target"] == 29020101
                )
                for k in (1, 2)
            ]
            totals = [sum(r["output"][k] for r in predicted) for k in (0, 1)]
            fitted["actorScale"] = [x / y for x, y in zip(source, totals)]
            estimated = runs(fitted, test)
        finally:
            sol.A["companion_splash"]["beidou"] = saved
        actual = [
            {
                "time": r["simulatedSeconds"],
                "win": r["outcome"] == "win",
                "remainingBossHp": r["bossHp"],
            }
            for r in test
        ]
        out["policies"][skill] = {
            "fitSeeds": [r["seed"] for r in train],
            "evaluationSeeds": [r["seed"] for r in test],
            "contactFit": risk,
            "fitPrefixSeconds": {"outgoing": 15, "incoming": 30},
            "actorDamageScale": fitted["actorScale"],
            "fit15sDamageTotals": {"observed": source, "model": totals},
            "raw": stats(uncal),
            "physicalWindowsOnly": stats(physical),
            "calibrated": stats(estimated),
            "observed": stats(actual),
            "evaluation": [
                {"seed": r["seed"], "observed": obs, "model": est}
                for r, obs, est in zip(test, actual, estimated)
            ],
        }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=2) + "\n", encoding="utf8")
    for k, r in out["policies"].items():
        print(k, r["raw"], r["calibrated"], r["observed"])


if __name__ == "__main__":
    main()
