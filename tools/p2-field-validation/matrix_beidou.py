"""Run a frozen matrix of boss HP, gear, controller and party through the original Web lab."""

import argparse
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from measure_beidou_solo import CONTROLLER, FILES

ROOT = Path(__file__).resolve().parents[2]
PLAN = json.loads((ROOT / "evidence/p2-beidou-matrix/plan.json").read_bytes())


def run(checkout, sol_dir, out, skill, gear, party, start, count, inspect_only, hp=None):
    hp = PLAN["hp"] if hp is None else hp
    assert isinstance(hp, int) and hp > 0
    if out.exists():
        with gzip.open(out) as existing:
            for line in existing:
                row = json.loads(line)
                r = row["result"]
                assert (
                    row["gameBuild"] == PLAN["stage"]
                    and row["setup"]["bossHp"] == hp
                )
                assert (r["skill"], r["gear"], r["party"]) == (
                    skill,
                    gear,
                    "solo" if party == "solo" else "ayaka",
                )
    sys.path.insert(0, str(sol_dir.resolve()))
    import simulate as sol

    model = json.loads((sol_dir / "results.json").read_bytes())
    actors = sol.party_for(58, gear, "duo", model["p2_rules"])
    expected = [
        {
            k: a[k]
            for k in (
                "atk",
                "maxhp",
                "crit",
                "crit_dmg",
                "normal_bonus",
                "skill_bonus",
                "element_bonus",
            )
        }
        for a in actors
    ]
    assert actors[1]["who"] == "ayaka"
    gs = PLAN["gear"][gear]
    pol = PLAN["policies"][skill]
    opts = dict(
        gear=gear,
        upgrades=gs["weapon"],
        allyUpgrades=gs["allyWeapon"],
        heroItems=gs["hero"],
        allyItems=gs["ally"],
        expected={"p2": [[a["atk"], a["maxhp"]] for a in actors] + [hp]},
    )
    # Web retains Ayaka's default +10 HP flower when an artifact flower is absent.
    web_expected = [dict(a) for a in expected]
    if not gs["ally"]:
        assert expected[1]["maxhp"] == 604
        web_expected[1]["maxhp"] += 10
        opts["expected"]["p2"][1][1] += 10
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        dest = Path(tmp) / "tools"
        dest.mkdir()
        for f in FILES:
            (dest / f).write_bytes(
                subprocess.check_output(
                    ["git", "show", f"{CONTROLLER}:tools/{f}"], cwd=ROOT
                )
            )
        runner = dest / FILES[0]
        code = runner.read_text(encoding="utf8")

        def inject(old, new):
            nonlocal code
            assert code.count(old) == 1, old
            code = code.replace(old, new)

        inject(
            'choices=["regular", "expert"]', 'choices=["novice", "regular", "expert"]'
        )
        anchor = "    case = CASES[args.boss]"
        override = """    import p2_web_trial
    read=p2_web_trial.read_proposals
    def apply(root):
        data=read(root)
        assert data['stygian']['id']=='beidou:hard' and data['stygian']['P2']['hp']==500100
        data['stygian']['P2']['hp']=HP_TRIAL
        return data
    p2_web_trial.read_proposals=apply
"""
        inject(anchor, override.replace("HP_TRIAL", str(hp)) + anchor + "\n    case.update(" + repr(opts) + ")")
        if party == "solo":
            anchor = '        core.action(s, "stygian_start:beidou:hard:troupe")'
            inject(anchor, "        s.actors[2].hp=0\n" + anchor)
            inject('party=case["ally"],', 'party="solo",')
        anchor = "    s.inventory.combatRng = seed"
        checks = """    receipt=[]
    for i,model_stats in enumerate(MODEL,1):
        actor=s.actors[i]
        real={'atk':actor.atk,'maxhp':actor.maxhp,'crit':actor.critRate,'crit_dmg':actor.critDamageBonus,
              'normal_bonus':actor.normalBonus,'skill_bonus':actor.skillBonus,'element_bonus':actor.elementBonus}
        assert all(abs(val-model_stats[k])<1e-7 for k,val in real.items()),(model_stats,real)
        receipt.append(real)
    result['verifiedActorStats']=receipt
    result['openingHP']=[s.actors[1].hp,s.actors[2].hp]
"""
        inject(anchor, checks.replace("MODEL", repr(web_expected)) + anchor)
        inject(
            'decisionTicks=21 if args.skill == "regular" else 12,',
            "decisionTicks=" + str(pol["decision"]) + ",",
        )
        if skill == "regular":
            probe = dest / "p2_beidou_probe.js"
            original = probe.read_text(encoding="utf8")
            assert original.count("elapsed-firstSeen<12") == 1
            probe.write_text(
                original.replace("elapsed-firstSeen<12", "elapsed-firstSeen<24"),
                encoding="utf8",
            )
        inject(
            "result['verifiedActorStats']=receipt",
            "result['solPredictedStats']="
            + repr(expected)
            + "\n    result['verifiedActorStats']=receipt",
        )
        runner.write_text(code, encoding="utf8")
        args = [
            sys.executable,
            str(runner),
            "--game-root",
            str(checkout.resolve()),
            "--variant",
            "p2",
            "--boss",
            "beidou-hard",
            "--skill",
            skill,
            "--beidou-probe",
            "stock" if skill == "novice" else "wait-walk",
            "--seeds",
            str(count),
            "--seed-start",
            str(start),
            "--out",
            str(out.resolve()),
        ]
        if inspect_only:
            args.append("--inspect")
        subprocess.run(args, check=True, cwd=ROOT)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("game", "sol", "out"):
        p.add_argument(n, type=Path)
    p.add_argument("skill", choices=PLAN["policies"])
    p.add_argument("gear", choices=PLAN["gear"])
    p.add_argument("party", choices=["solo", "duo"])
    p.add_argument("--independent", action="store_true")
    p.add_argument("--hp", type=int, help="Override only the verified experimental boss HP")
    p.add_argument("--seed-start", type=int)
    p.add_argument("--seeds", type=int)
    p.add_argument("--inspect", action="store_true")
    a = p.parse_args()
    if a.independent:
        assert (a.skill, a.gear) == ("expert", "ahead")
    ids = (
        PLAN["independent_expert_ahead_seed_indices"]
        if a.independent
        else PLAN["grid_seed_indices"]
    )
    if (a.seed_start is None) != (a.seeds is None):
        p.error("Supply --seed-start and --seeds together")
    if a.seed_start is not None:
        if a.seed_start < 0 or a.seeds <= 0 or a.independent:
            p.error("Use a nonnegative custom start and positive count without --independent")
        ids = range(a.seed_start, a.seed_start + a.seeds)
    run(a.game, a.sol, a.out, a.skill, a.gear, a.party, ids[0], len(ids), a.inspect, a.hp)


if __name__ == "__main__":
    main()
