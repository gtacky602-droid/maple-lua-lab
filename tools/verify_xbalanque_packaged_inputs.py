"""Repeat the checked Xbalanque controls against byte-verified native stage Lua."""

import argparse
import json
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import audit_boss_reaction_routes as engine
import audit_xbalanque_close_inputs as single
import audit_xbalanque_timing_candidate as compound
from audit_capitano_close_timing import packed_runtime


def verify(gil, output, version):
    ctx, lua = packed_runtime(gil, gil.parent, gil.stem)
    ref = json.loads(
        (
            engine.ROOT / "evidence/boss-geometry/xbalanque-timing-candidate.json"
        ).read_text(encoding="utf8")
    )
    expected = compound.SELECTED if version == "shared" else compound.ORIGINAL
    rows, chains = [], []
    with ExitStack() as contexts:
        for module, name, value in (
            (engine, "C", ctx.C),
            (engine, "L", lua),
            (engine, "empty", lua.table()),
            (single, "C", ctx.C),
            (compound, "C", ctx.C),
            (compound, "L", lua),
        ):
            contexts.enter_context(patch.object(module, name, value))
        for row in ref["single"]:
            if row["firstActive"] != expected[row["move"]]:
                continue
            actual = single.run(
                *(
                    row[k]
                    for k in ("move", "route", "reaction", "delay", "offset", "mode")
                )
            )
            assert actual == row, (actual, row)
            rows.append(actual)
        for row in ref["chains"]:
            if row["version"] != version:
                continue
            actual = compound.chain(
                row["variant"],
                "actual",
                *(
                    row[k]
                    for k in ("mode", "offset", "reaction", "delay", "idle", "route")
                ),
            )
            assert actual == dict(row, version="actual"), (actual, row)
            chains.append(actual)
    assert (len(rows), len(chains)) == (252, 156)
    summary = dict(
        stage=gil.stem,
        single=len(rows),
        walkAvoided=sum(not r["hits"] for r in rows if r["route"] == "cross"),
        idleHit=sum(bool(r["hits"]) for r in rows if r["route"] == "idle"),
        chain=len(chains),
        nearAvoided=sum(not r["hits"] for r in chains if r["route"] == "near"),
        chainIdleHit=sum(bool(r["hits"]) for r in chains if r["idle"]),
    )
    output.write_text(
        json.dumps(
            dict(summary=summary, single=rows, chains=chains),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + "\n",
        encoding="utf8",
    )
    print(summary)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("gil", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("version", choices=("baseline", "shared"))
    a = p.parse_args()
    verify(a.gil, a.output, a.version)
