"""Report real per-target damage before jumping and after landing, using the same target."""

import argparse
import gzip
import json
from pathlib import Path
from statistics import mean


def describe(rows):
    kills = [r for r in rows if r["stop"] == "kill"]
    reached = [r for r in rows if r.get("landing")]
    ground = []
    high = []
    for r in reached:
        ground.extend(p for p in r["pulses"] if p[0] < r["airborne"])
        high.extend(p for p in r["pulses"] if p[0] >= r["landing"] and p[1] == "normal")
        assert (
            r["team"] == [r["enemyHP"]]
            and sum(p[2] for p in r["pulses"]) == r["enemyHP"]
        )

    def xs(ps):
        vals = [round(abs(p[6] - p[4]), 2) for p in ps]
        return [min(vals), max(vals)]

    pairs = []
    for r in reached:
        ground_probe = next(
            p for p in r["pulses"] if p[1] == "normal" and p[0] < r["airborne"]
        )
        upper_hit = next(
            p
            for p in r["pulses"]
            if p[1] == "normal" and p[0] >= r["landing"] and p[2] > 0
        )
        pairs.append(dict(seed=r["seed"], ground=ground_probe, upper=upper_hit))
    return dict(
        n=len(rows),
        target=rows[0]["target"],
        reached=len(reached),
        kills=len(kills),
        down=sum(bool(r["down"]) for r in rows),
        timeout=sum(r["stop"] == "timeout" for r in rows),
        ground_normal_hits=sum(p[2] > 0 for p in ground),
        ground_normal_pulses=len(ground),
        ground_hit_others=sum(p[3] > 0 and p[2] == 0 for p in ground),
        upper_normal_hits=sum(p[2] > 0 for p in high),
        upper_normal_pulses=len(high),
        ground_target_dx_px=xs(ground),
        upper_hit_dx_px=xs([p for p in high if p[2] > 0]),
        matched_actor_x=sum(p["ground"][4] == p["upper"][4] for p in pairs),
        matched_pairs=pairs,
        first_air_s=mean(r["airborne"] / 60 for r in reached),
        landing_s=mean(r["landing"] / 60 for r in reached),
        first_hit_s=mean(r["firstHit"] / 60 for r in kills),
        after_first_hit_s=mean((r["kill"] - r["firstHit"]) / 60 for r in kills),
        total_s=mean(r["kill"] / 60 for r in kills),
        hits_taken_mean=mean(len(r["taken"]) for r in rows),
        reactions=sum(len(r["reactions"]) for r in rows),
        companion_target_damage=sum(sum(r["team"][1:]) for r in rows),
        actor_ground_y=rows[0]["entry"]["actorY"],
        target_y=rows[0]["entry"]["y"],
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sample", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    raw = [
        json.loads(gzip.decompress(f.read_bytes()))
        for f in sorted(args.sample.glob("L*-s*.json.gz"))
    ]
    assert all(len([r for r in raw if r["level"] == lv]) == 12 for lv in (13, 38))
    res = {lv: describe([r for r in raw if r["level"] == lv]) for lv in (13, 38)}
    args.out.mkdir(exist_ok=True, parents=True)
    (args.out / "upper.json").write_text(
        json.dumps(res, indent=2) + "\n", encoding="utf8"
    )
    (args.out / "upper-seeds.json.gz").write_bytes(
        gzip.compress(json.dumps(raw, separators=(",", ":")).encode(), mtime=0)
    )


if __name__ == "__main__":
    main()
