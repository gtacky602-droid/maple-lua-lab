"""Evaluate Sol's original Beidou fight and an independently fitted hard-mode phase replay."""

import argparse
import bisect
from collections import Counter, defaultdict
import gzip
import hashlib
import inspect
import json
from pathlib import Path
import random
from statistics import mean, median
import sys

ROOT = Path(__file__).resolve().parents[2]
BASE_HP = 500100
LIFE = (992, 730)
CAP = 595
EXTRA = {"quiet": 22, "baited": 54, "wake": 9, "sweep": 9, "overhead": 22}


def load_runs(path):
    rows = []
    with gzip.open(path) as stream:
        for line in stream:
            row = json.loads(line)
            assert row["gameBuild"].startswith("37dd35fd") and row["variant"] == "p2"
            r = row["result"]
            assert (
                row["setup"]["actors"] == [[570, 992], [235, 730]]
                and r["opening"]["bossHp"] == BASE_HP
            )
            assert r["seed"] == row["seed"]
            assert (
                sum(e["amount"] for e in r["damageEvents"] if e["target"] == 990002)
                == BASE_HP - r["bossHp"]
            )
            rows.append(r)
    return rows


def metrics(when, boss, actor_hp, end):
    return dict(
        outcome=end,
        seconds=when,
        boss_hp=max(0, boss),
        hero_hp=max(0, actor_hp[0]),
        ally_hp=max(0, actor_hp[1]),
        dps=(BASE_HP - max(boss, 0)) / when,
    )


def observed(r):
    hp = list(LIFE)
    for e in r["hurtEvents"]:
        assert e["amount"] == CAP
        a = e["actor"] - 1
        hp[a] = max(0, hp[a] - e["amount"])
    # The terminal Web frame may already contain fully healed actors after party return.
    outcome = "win" if r["bossHp"] <= 0 else "wipe" if max(hp) == 0 else "timeout"
    if outcome == "timeout":
        assert r["terminalState"]["remaining"] == 0
    return metrics(r["simulatedSeconds"], r["bossHp"], hp, outcome)


def summary(rows):
    return dict(
        count=len(rows),
        outcomes=dict(Counter(r["outcome"] for r in rows)),
        **{
            k: mean(r[k] for r in rows)
            for k in ("seconds", "boss_hp", "hero_hp", "ally_hp", "dps")
        },
    )


def original(sol, results):
    boss = next(b for b in sol.FX["stygian_bosses"] if b["id"] == "beidou:hard")
    enemy = sol.boss_enemy(boss, results["boss_overrides"]["P2"]["stygian|beidou:hard"])
    party = sol.party_for(58, "ahead", "duo", results["p2_rules"])
    assert [(p["atk"], p["maxhp"]) for p in party] == [(570, 992), (235, 730)]
    # Preserve all simulation instructions and RNG calls, add fields to the return value.
    code = inspect.getsource(sol.fight)
    anchor = "return {'win': won, 'time':"
    assert code.count(anchor) == 1
    namespace = vars(sol).copy()
    exec(
        code.replace(
            anchor,
            "return {'residual': hp, 'actorHP': [a.hp for a in actors], 'win': won, 'time':",
        ),
        namespace,
    )
    name = "boss|P2|stygian|beidou:hard|skilled|ahead|duo"

    def replay(seed):
        r = namespace["fight"](seed, party, enemy, sol.A["skill_tiers"]["skilled"])
        return metrics(
            r["time"],
            r["residual"],
            r["actorHP"],
            "win" if r["win"] else "timeout" if r["cause"] == "timeout" else "wipe",
        )

    control = summary(
        [replay(sol.condition_seed(name) * 1000003 + i) for i in range(1000)]
    )
    published = next(r for r in results["bosses"] if r["id"] == name)
    assert control["outcomes"]["win"] / 1000 == published["win_rate"]
    assert control["outcomes"]["timeout"] / 1000 == published["timeout_rate"]
    return control, replay


def fit(rows, baited_lock):
    exposure = Counter()
    damage = Counter()
    masks = defaultdict(list)
    guards = []
    approaches = []
    for r in rows:
        # Browser snapshots are sampled at 6 ticks; use the phase already visible at that sample.
        phases = r["phases"]
        ticks = [p[0] for p in phases]
        end = r["elapsedTicks"]
        hurt = r["hurtEvents"]
        death = []
        for a in (1, 2):
            impacts = [round(e["t"] * 60) for e in hurt if e["actor"] == a]
            death.append(impacts[1] if len(impacts) > 1 else end)
        for i, (start, card, phase) in enumerate(phases):
            finish = ticks[i + 1] if i + 1 < len(ticks) else end
            if phase == "guard" and finish < end:
                reply = phases[i + 1][1]
                if reply in ("quiet", "baited"):
                    guards.append((reply, finish - start))
            begins_turn = phase == "guard" or (
                phase == "tell" and card in ("sweep", "overhead")
            )
            if begins_turn and i > 0 and phases[i - 1][2] != "approach":
                approaches.append(1)
            if phase == "approach" and finish < end:
                approaches.append(finish - start)
            vulnerable_start = start + (
                baited_lock if phase == "tell" and card == "baited" else 0
            )
            for a in (0, 1):
                exposure[(phase, a)] += (
                    max(0, min(finish, death[a]) - vulnerable_start) / 60
                )
            if phase != "strike" or card not in EXTRA:
                continue
            # Match true sourceSkill and hit time near the visible strike. Censor a final
            # partial strike if impactStart has not been reached and no hit was observed.
            hits = [
                e
                for e in hurt
                if e["sourceSkill"] == card and start - 6 <= e["t"] * 60 <= finish + 6
            ]
            if finish == end and finish - start < 7 and not hits:
                continue
            pair = tuple(sorted({e["actor"] - 1 for e in hits}))
            alive = tuple(a for a in (0, 1) if death[a] >= start - 3)
            masks[card, alive].append(pair)
        for e in r["damageEvents"]:
            at = e["at"] * 60
            # Effect may occur just before the next six-tick phase notification.
            phase = phases[max(0, bisect.bisect_right(ticks, at) - 1)][2]
            damage[phase, e["actor"] - 1] += e["amount"]
    rates = {
        k: (0 if k[0] in ("intro", "guard") else damage[k] / max(0.001, v))
        for k, v in exposure.items()
    }
    return rates, masks, guards, approaches


def forecast(seed, cal, spec):
    rng = random.Random(seed)
    rates, masks, guards, approaches = cal
    t = spec["timing"]
    mode = next(r for r in spec["modes"] if r["id"] == "hard")
    hp = list(LIFE)
    boss = BASE_HP
    tick = 0
    turn = 0

    def phase(name, duration):
        nonlocal tick, boss
        if done():
            return
        duration = min(duration, 10800 - tick)
        rate = sum(rates.get((name, a), 0) for a in (0, 1) if hp[a] > 0)
        if rate and duration * rate / 60 >= boss:
            duration = max(1, round(boss * 60 / rate))
        boss -= duration * rate / 60
        tick += duration

    def done():
        return boss <= 0 or tick >= 10800 or not any(hp)

    def strike(card):
        lock = t["baitedLock"] if card == "baited" else 0
        if lock:
            phase("blocked", lock)
        phase(
            "tell",
            (mode["quickTell"] if card == "baited" else mode["tell"])
            + EXTRA[card]
            - lock,
        )
        phase("strike", t["impactStart"])
        if done():
            return
        alive = tuple(i for i in (0, 1) if hp[i] > 0)
        choices = masks.get((card, alive)) or [
            v for (k, _), lst in masks.items() if k == card for v in lst
        ]
        # An unobserved card cannot supply a fitted injury probability.
        if choices:
            for a in rng.choice(choices):
                hp[a] = max(0, hp[a] - CAP)
        if not done():
            phase("strike", t["action"] - t["impactStart"])

    phase("intro", t["intro"])
    while not done():
        turn += 1
        # The default 1-tick approach is below the browser sampling interval.
        phase("approach", rng.choice(approaches))
        if turn % 2:
            card, guard_span = rng.choice(guards)
            phase("guard", mode["guard"] if card == "quiet" else guard_span)
        else:
            card = "sweep" if turn % 4 == 2 else "overhead"
        strike(card)
        if not done() and card in ("baited", "overhead"):
            strike("wake")
        if not done():
            window = {
                "quiet": "guardWithdrewRecovery",
                "baited": "guardStruckRecovery",
            }.get(card, "ordinaryRecovery")
            phase("recover", int(t[window] * mode["openScale"] + 0.5))
    return metrics(
        tick / 60,
        boss,
        hp,
        "win" if boss <= 0 else "wipe" if not any(hp) else "timeout",
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("sol", "stock", "wait", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    sys.path.insert(0, str(a.sol.resolve()))
    import simulate as sol

    results = json.loads((a.sol / "results.json").read_bytes())
    baseline, orig = original(sol, results)
    spec = json.loads((ROOT / "content/stygian-matches.json").read_bytes())["matches"][
        "beidou"
    ]
    data = {"stock": load_runs(a.stock), "wait-walk": load_runs(a.wait)}
    assert len(data["stock"]) == 30 and len(data["wait-walk"]) >= 6
    training = {r["seed"] for i, r in enumerate(data["stock"]) if i % 2 == 0}
    assert {r["seed"] for r in data["wait-walk"]} <= {r["seed"] for r in data["stock"]}
    report = {
        "sol_published_1000": baseline,
        "sources": {
            str(path.name): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (
                a.stock,
                a.wait,
                a.sol / "simulate.py",
                a.sol / "fixtures.json",
                a.sol / "results.json",
            )
        },
    }
    for policy, rows in data.items():
        train = [r for r in rows if r["seed"] in training]
        hold = [r for r in rows if r["seed"] not in training]
        assert train and hold
        cal = fit(train, spec["timing"]["baitedLock"])
        table = []
        for r in hold:
            seed = r["seed"]
            table.append(
                dict(
                    seed=seed,
                    web=observed(r),
                    sol=orig(seed),
                    adjusted=forecast(seed, cal, spec),
                )
            )
        train_details = {
            "observed_effective_dps_by_phase_and_living_role": {
                f"{k[0]}-{k[1] + 1}": v for k, v in cal[0].items()
            },
            "joint_hits": {
                str(k): dict(Counter(str(v) for v in vs)) for k, vs in cal[1].items()
            },
            "completed_guard_reply_and_ticks": cal[2],
            "approach_ticks": cal[3],
        }
        error = {
            model: {
                k: mean(abs(x[model][k] - x["web"][k]) for x in table)
                for k in ("boss_hp", "seconds", "dps", "hero_hp", "ally_hp")
            }
            for model in ("sol", "adjusted")
        }
        report[policy] = dict(
            heldout_mean_absolute_error=error,
            training_seeds=[r["seed"] for r in train],
            heldout=table,
            fit=train_details,
            training_web=summary([observed(r) for r in train]),
            summaries={
                k: summary([x[k] for x in table]) for k in ("web", "sol", "adjusted")
            },
        )
    a.out.parent.mkdir(exist_ok=True, parents=True)
    a.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
