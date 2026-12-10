"""Verify the single lethal slash via real flower activations on both sides."""

from argparse import ArgumentParser
import json
from pathlib import Path
import audit_boss_reaction_routes as engine
import audit_raiden_flower_inputs as flower
from audit_capitano_close_timing import packed_runtime
from audit_surveyor_pendulum_inputs import CONDITIONS

if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    a = p.parse_args()
    if a.packed:
        ctx, vm = packed_runtime(a.packed, a.packed.parent, a.packed.stem)
        flower.C = engine.C = ctx.C
        engine.L, engine.empty = vm, vm.table()
    records = []
    for mirror in (False, True):
        for upper in (False, True):
            for r, d, idle in [(0, 0, True)] + [(r, d, False) for r, d in CONDITIONS]:
                row = flower.run(r, d, idle, upper, mirror)
                assert row["result"] == ("hit" if idle else "protected"), row
                assert (row["hp_after"] < row["hp_before"]) == idle, row
                row["side"] = "right" if mirror else "left"
                records.append(row)
    a.out.write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(
        len(records),
        "flower trials",
        sum(r["result"] == "protected" for r in records),
        "protected",
    )
