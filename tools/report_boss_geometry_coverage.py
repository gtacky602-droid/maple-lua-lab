"""Reconcile the common frame audit and independent boss-specific geometry audits."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "evidence" / "boss-geometry"
ADDITIONAL = {
    "weekly/andrius": ("andrius-spin/results.json", "andrius-spin/stage.json", "failedFrames"),
    "weekly/primal_fire": ("primal-trials/results.json", "primal-trials/stage.json", "failedFrames"),
    "weekly/game_before_gate": ("gate-king-steps/results.json", "gate-king-steps/stage.json", "failedFrames"),
    "stygian/ronova": ("ronova-bolts/results.json", "ronova-bolts/stage.json", "failedFrames"),
    "stygian/beidou": ("beidou-duel/results.json", "beidou-duel/stage.json", "failedFrames"),
    "weekly/signora": ("signora-cocoon/results.json", "signora-cocoon/stage.json", "failedFrames"),
    "stygian/rerir": ("rerir-spikes/results.json", "rerir-spikes/stage.json", "failedFrames"),
    "weekly/raiden": ("raiden-arms/results.json", "raiden-arms/stage.json", "failedFrames"),
    "weekly/childe": ("childe-web/results.json", "childe-r472.json", "newFailed"),
    "weekly/shouki": ("shouki-arm-web/results.json", "shouki-r481.json", "candidateFailed"),
    "weekly/knave": ("knave-web/results.json", "knave-r474.json", "candidateFailedContactFrames"),
    "stygian/wanderer": ("wanderer-web/results.json", "wanderer-r469.json", "candidateFailedFrames"),
}


def load(relative):
    return json.loads((ROOT / relative).read_bytes())


def report():
    base = load("results.json")
    if not all(cast["pass"] for cast in base["casts"]):
        raise ValueError("The common frame audit contains failures")
    cards = {boss: {key for key, passed in flags.items() if passed} for boss, flags in base["coverage"].items()}
    groups = [{"source": "results.json", "cases": len(base["casts"])}]
    groups_to_check = list(ADDITIONAL.items()) + [
        ("weekly/andrius", ("andrius-leap/results.json", "andrius-leap/stage.json", "failedFrames")),
        ("weekly/andrius", ("andrius-wave/results.json", "andrius-wave/stage.json", "failedFrames")),
        ("weekly/andrius", ("andrius-swipe/results.json", "andrius-swipe/stage.json", "failedFrames")),
        ("stygian/ronova", ("ronova-finale/results.json", "ronova-finale/stage.json", "failedFrames")),
        ("weekly/andrius", ("andrius-charge/results.json", "andrius-charge/stage.json", "failedFrames")),
        ("weekly/game_before_gate", ("gate-ring-landings/results.json", "gate-ring-landings/stage.json", "failedFrames")),
        ("stygian/rerir", ("rerir-trials/results.json", "rerir-trials/stage.json", "failedTicks")),
        ("weekly/raiden", ("raiden-post-waves/results.json", "raiden-post-waves/stage.json", "failedFrames")),
        ("weekly/primal_fire", ("primal-fire-moves/results.json", "primal-fire-moves/stage.json", "failedFrames")),
        ("weekly/raiden", ("raiden-eyes/results.json", "raiden-eyes/stage.json", "failedFrames")),
        ("weekly/narwhal", ("narwhal-moves/results.json", "narwhal-moves/stage.json", "failedFrames")),
        ("weekly/shouki", ("shouki-remaining/results.json", "shouki-r483.json", "candidateFailed")),
        ("weekly/heretic", ("heretic-remaining/results.json", "heretic-remaining/stage.json", "failedFrames")),
        ("weekly/false_moon", ("false-moon-remaining/results.json", "false-moon-remaining/stage.json", "failedFrames")),
        ("weekly/andrius", ("andrius-remaining/results.json", "andrius-remaining/stage.json", "failedFrames")),
        ("weekly/dvalin", ("dvalin-remaining/results.json", "dvalin-remaining/stage.json", "failedFrames")),
        ("stygian/ronova", ("ronova-remaining/results.json", "ronova-remaining/stage.json", "failedFrames")),
        ("weekly/apep", ("apep-moves/results.json", "apep-moves/stage.json", "failedFrames")),
        ("weekly/raiden", ("raiden-remaining/results.json", "raiden-remaining/stage.json", "failedFrames")),
        ("weekly/game_before_gate", ("gate-remaining/results.json", "gate-remaining/stage.json", "failedFrames")),
    ]
    for boss, (matrix_path, packed_path, failed_key) in groups_to_check:
        rows = load(matrix_path)["cases"]
        packed = load(packed_path)["geometry"]
        if packed["cases"] != len(rows) or packed[failed_key] or any(item["failedTicks"] for item in rows.values()):
            raise ValueError(f"{boss} has missing packed cases or geometry failures")
        by_move = {}
        for name in rows:
            move, *variant = name.split("-")
            by_move.setdefault(move, set()).update(part for part in variant if part in ("L", "R"))
        if any(sides != {"L", "R"} for sides in by_move.values()):
            raise ValueError(f"{boss} has a move without both facings")
        if not by_move.keys() <= base["coverage"][boss].keys():
            raise ValueError(f"{boss} has a move missing from the roster")
        cards[boss].update(by_move)
        groups.append({"boss": boss, "source": matrix_path, "packed": packed_path, "cases": len(rows)})
    by_boss = {}
    for boss, flags in base["coverage"].items():
        by_boss[boss] = {"measured": sorted(cards[boss]), "remaining": sorted(set(flags)-cards[boss])}
    measured = sum(len(moves) for moves in cards.values())
    total = sum(len(flags) for flags in base["coverage"].values())
    return {"totalMoves": total, "measuredMoves": measured, "remainingMoves": total-measured,
            "groups": groups, "byBoss": by_boss}


def check_table(result):
    lines = (ROOT / "COVERAGE.md").read_text(encoding="utf8").splitlines()
    text = f"計{result['totalMoves']}技のうち、{result['measuredMoves']}技を検査済み。残り{result['remainingMoves']}技。"
    if not any(text in line for line in lines):
        raise ValueError("The overall coverage statement in COVERAGE.md is stale")
    found = set()
    for line in lines:
        if not line.startswith(("| weekly/", "| stygian/")):
            continue
        boss, total, _, remaining = [part.strip() for part in line.strip("|").split("|")]
        row = result["byBoss"][boss]
        printed = set() if remaining == "—" else set(remaining.split("、"))
        if printed != set(row["remaining"]) or int(total) != len(row["measured"])+len(row["remaining"]):
            raise ValueError(f"The Markdown row for {boss} differs from its measured move IDs")
        found.add(boss)
    if found != result["byBoss"].keys():
        raise ValueError("The Markdown table has missing bosses")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the committed index and Markdown")
    args = parser.parse_args()
    data = report()
    index = ROOT / "move-coverage.json"
    if args.check:
        if load(index.name) != data:
            parser.error(f"{index.name} needs regeneration")
        check_table(data)
    else:
        index.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    print(f"{data['measuredMoves']}/{data['totalMoves']} moves, {data['remainingMoves']} remaining")
