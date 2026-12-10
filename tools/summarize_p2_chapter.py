"""Summarize paired Web contact results without assuming a player position mix."""

import json
from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path
from statistics import mean


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["position"], r["skill"], r["party"], r["weaponTier"]].append(r)
    output = []
    for (position, skill, party, tier), group in sorted(groups.items()):
        wins = [r["seconds"] for r in group if r["result"] == "win"]
        losses = [r["seconds"] for r in group if r["result"] == "wipe"]
        totals = {k: sum(r["contact"][k] for r in group) for k in group[0]["contact"]}
        hp_totals = [
            sum(r["receivedDamage"].get(f"{actor}/mond-watchtower-1", 0) for r in group)
            for actor in (1, 2)
        ]
        assert all(x % 67 == 0 for x in hp_totals)
        output.append(
            {
                "position": position,
                "skill": skill,
                "party": party,
                "weaponTier": tier,
                "trials": len(group),
                "wins": len(wins),
                "wipes": len(losses),
                "winMeanSeconds": round(mean(wins), 3) if wins else None,
                "wipeMeanSeconds": round(mean(losses), 3) if losses else None,
                "winTimesSeconds": wins,
                "contact": totals,
                "travelerWithinFractionWhileAlive": round(
                    totals["travelerWithin"] / totals["travelerAlive"], 4
                )
                if totals["travelerAlive"]
                else None,
                "timeInRangeFraction": round(
                    totals["inRangeFrames"] / totals["combatFrames"], 4
                )
                if totals["combatFrames"]
                else None,
                "travelerAndCompanionContactDamage": hp_totals,
            }
        )
    return output


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    rows = summarize(json.loads(args.input.read_bytes())["rows"])
    args.output.write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
