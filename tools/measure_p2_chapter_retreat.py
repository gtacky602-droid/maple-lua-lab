"""Run the single predeclared moving policy on ten seeds in the opt-in Web VM."""

import argparse
import json
import sys
from pathlib import Path

from measure_p2_chapter import SEEDS, trial, write

# Preserved original five paired seeds, followed by five fixed seeds (+97).
RETREAT_SEEDS = (*SEEDS, 18590, 18687, 18784, 18881, 18978)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("experiment", type=Path)
    p.add_argument("save", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    sys.path.insert(0, str(a.experiment.resolve()))
    from runtime import native, runtime

    saved = json.loads(a.save.read_bytes())
    lua, core = runtime(p2_trial=True)
    lua.execute(
        Path(__file__)
        .with_name("observe_chapter_contact.lua")
        .read_text(encoding="utf8")
    )(core)
    rows = []
    for seed in RETREAT_SEEDS:
        row = trial(core, lua, saved, seed, 4, "duo", "average", native, "retreat")
        rows.append(row)
        print(seed, row["result"], row["seconds"], row["bossHp"], flush=True)
    write(
        a.out,
        {
            "policy": "approach at 42px on current side, retreat to 90px after seeing !, return at warning end",
            "reactionMeanSeconds": 0.35,
            "reactionStandardDeviation": 0.25,
            "warningMissChance": 0.10,
            "attackIdleChancePer12Ticks": 0.15,
            "potions": 0,
            "seeds": RETREAT_SEEDS,
            "rows": rows,
        },
    )


if __name__ == "__main__":
    main()
