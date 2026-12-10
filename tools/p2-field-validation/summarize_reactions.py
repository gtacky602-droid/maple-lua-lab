"""Separate direct and swirl damage by actual target, actor and aura origin."""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path
from statistics import mean


def analyse(r, held):
    d = r["duo"]
    tid = d["targetId"]
    assert d["held"] is held and d["active"] == 1
    assert d["ally"] == "amber" and d["allyAtk"] == 117 and d["allyHP"] == 444
    totals = Counter()
    for h in d["hits"]:
        target = "target" if h["id"] == tid else "others"
        kind = "direct"
        if h["reaction"]:
            assert (
                h["actor"] == 1
                and h["element"] == "pyro"
                and h["key"] == "reaction:swirl"
            )
            kind = "swirl"
        actor = "traveler" if h["actor"] == 1 else "amber"
        totals[f"{target}_{actor}_{kind}"] += h["value"]
        if target == "target" and kind == "swirl":
            assert "trigger" in h
            totals[
                "swirl_from_target" if h["trigger"] == tid else "swirl_from_neighbor"
            ] += h["value"]
    assert (
        sum(n for k, n in totals.items() if k.startswith("target_"))
        == r["enemyHP"] - d["targetHP"]
    )
    assert all(h["actor"] in (1, 2) for h in d["hits"])
    abilities = [e for e in d["reactions"] if e["kind"] == "swirl" and e["id"] == tid]
    applications = [
        e for e in d["reactions"] if e["kind"] == "apply" and e["id"] == tid
    ]
    assert all(e["auraOwner"] == 2 and e["owner"] == 1 for e in abilities)
    if held:
        assert not abilities and not applications and not totals["target_amber_direct"]
    else:
        assert applications and abilities
        assert applications[0]["time"] <= abilities[0]["time"]
    return dict(
        seed=r["seed"],
        **totals,
        target_hp_start=r["enemyHP"],
        target_hp_end=d["targetHP"],
        target_kills=sum(k["id"] == tid for k in d["kills"]),
        extra_kills=sum(k["id"] != tid for k in d["kills"]),
        traveler_hp_end=d["endTravelerHP"],
        amber_hp_end=d["endAllyHP"],
        ttk=r["elapsed"] / 60,
        target_pyro_applications=len(applications),
        swirl_triggered_on_target=len(abilities),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("attack", "hold", "out"):
        p.add_argument(k, type=Path)
    args = p.parse_args()
    raw = {}
    report = {}
    for key in ("attack", "hold"):
        raw[key] = [
            json.loads(gzip.decompress(f.read_bytes()))
            for f in sorted(getattr(args, key).glob("L38-s*.json.gz"))
        ]
        assert len(raw[key]) == 8
        rows = [analyse(r, key == "hold") for r in raw[key]]
        metrics = set().union(*(r.keys() for r in rows)) - {"seed"}
        report[key] = dict(
            rows=rows,
            mean={k: mean(r.get(k, 0) for r in rows) for k in sorted(metrics)},
        )
    assert [r["seed"] for r in raw["attack"]] == [r["seed"] for r in raw["hold"]]
    args.out.mkdir(exist_ok=True, parents=True)
    (args.out / "reaction-events.json.gz").write_bytes(
        gzip.compress(json.dumps(raw, separators=(",", ":")).encode(), mtime=0)
    )
    (args.out / "reaction.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
