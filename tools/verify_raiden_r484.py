"""Verify the 57 packed modules, arm geometry, inputs and fixed regression suite."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from audit_raiden_arm_geometry import raster, check_enclosure_controls, enclosed_region


def read(p):
    return json.loads(p.read_bytes())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify(stage_dir, work, out, stage_receipt=None):
    check_enclosure_controls()
    prefix = "MAPLE_R484"
    ev = stage_dir / "evidence"
    stage = read(ev / (prefix + "-build.json"))
    doctor = read(ev / "container.json")
    assert stage["baseStage"] == "MAPLE_R483" and stage["changedScripts"] == [
        "MapleLogic010"
    ]
    assert stage["loadTier"] == "high" and stage["readbackScripts"] == 57
    assert (
        stage["sha256"] == digest(stage_dir / (prefix + ".gil")) == doctor["sha256"]
        and doctor["valid"]
    )
    assert stage["scriptHashes"] == {
        p.stem: digest(p)
        for p in (stage_dir / "work" / prefix / "work/readback").glob("*.lua")
    }
    for kind, count in [("field", 50), ("weekly", 16)]:
        regress = read(ev / prefix / (kind + "-regression") / "summary.json")
        assert len(regress) == count and all(
            r["status"] == "passed" for r in regress.values()
        )
    ordinary = read(ev / prefix / "ordinary-regression.json")
    assert (
        len(ordinary["areas"]) == 7
        and ordinary["matchingFrames"] == 175
        and not ordinary["differences"]
    )
    channels = ["old-web", "r482", "web", "r484"]
    summaries = {
        ch: read(work / ("raiden-" + ch + "-r2") / "summary.json") for ch in channels
    }
    rows = {}
    worst_ink = 0
    for key, summary in summaries["web"].items():

        def trace(ch):
            p = work / ("raiden-" + ch + "-r2") / (key + ".json.gz")
            raw = gzip.decompress(p.read_bytes())
            assert hashlib.sha256(raw).hexdigest() == summaries[ch][key]["traceSHA256"]
            return json.loads(raw)

        traces = {ch: trace(ch) for ch in channels}
        assert all(len(v) == summary["frames"] for v in traces.values())
        for idx, base in enumerate(traces["old-web"]):
            for ch, trace_rows in traces.items():
                tick, hits, groups, missing, extra = trace_rows[idx]
                assert (tick, hits) == (idx, base[1]), (ch, key, tick)
                if hits:
                    truth = raster([[l, t, r - l, b - t] for _, l, t, r, b in hits])
                    region = enclosed_region(
                        raster(
                            [
                                rect
                                for start, rs in groups
                                if start <= tick
                                for rect in rs
                            ]
                        )
                    )
                    assert missing == int((truth & ~region).sum()) and extra == int(
                        (region & ~truth).sum()
                    )
                if ch not in ("web", "r484"):
                    continue
                assert missing == extra == 0, (ch, key, tick, missing, extra)
                if hits:
                    painted = raster(
                        [rect for start, rs in groups if start <= tick for rect in rs]
                    )
                    area = sum((r - l) * (b - t) for _, l, t, r, b in hits)
                    ratio = float(painted.sum() / area)
                    assert 0 < ratio < 0.65, (ch, key, tick, ratio)
                    worst_ink = max(worst_ink, ratio)
        assert (
            summaries["old-web"][key]["failedFrames"] > 0
            and summaries["r482"][key]["failedFrames"] > 0
        )
        assert (
            summaries["web"][key]["firstVisible"]
            == summaries["r484"][key]["firstVisible"]
        )
        name = key.rsplit("-", 1)
        label = name[0] + "-" + ("L" if name[1] == "left" else "R")
        rows[label] = dict(
            frames=summary["frames"],
            activeFrames=summary["activeFrames"],
            windows=summary["starts"],
            firstVisible=summary["firstVisible"],
            failedTicks=[],
        )
    geometry = dict(
        cases=len(rows),
        failedFrames=0,
        frames=sum(v["frames"] for v in rows.values()),
        activeFrames=sum(v["activeFrames"] for v in rows.values()),
        maximumPaintedFraction=round(worst_ink, 4),
        before={
            ch: {
                k: {n: v[n] for n in ("failedFrames", "maxMissingPx", "maxExtraPx")}
                for k, v in summaries[ch].items()
            }
            for ch in channels[:2]
        },
    )
    motions = {}
    for kind, files in [
        (
            "inputs",
            ["contour-web-inputs", "contour-r482-inputs", "contour-r484r2-inputs"],
        ),
        ("floor", ["contour-web-floor", "contour-r482-floor", "contour-r484r2-floor"]),
        ("contacts", ["web-contacts", "r482-contacts", "r484r2-contacts"]),
        ("flower", ["web-flower", "r482-flower", "r484r2-flower"]),
    ]:
        observed = [read(work / ("raiden-" + name + ".json")) for name in files]
        records = observed[0]
        assert all(v == records for v in observed), kind
        info = {"trials": len(records), "matched": files}
        if kind in ("floor", "inputs"):
            for k in sorted({r[0] for r in records}):
                group = [r for r in records if r[0] == k]
                active = [r for r in group if r[4] != "idle"]
                safe = {tuple(r[1:4]) for r in active if not r[6]}
                total = {tuple(r[1:4]) for r in active}
                idle = sum(bool(r[6]) for r in group if r[4] == "idle")
                assert safe == total and idle > 0
                info[k] = {
                    "reachable": len(safe),
                    "cells": len(total),
                    "stationaryDamaged": idle,
                    "stationaryTotal": sum(r[4] == "idle" for r in group),
                }
        motions[kind] = info
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps({"cases": rows}, indent=2) + "\n")
    report = {
        "stage": {k: v for k, v in stage.items() if k != "scriptHashes"},
        "geometry": geometry,
        "movement": motions,
        "regressions": {
            "field": 50,
            "weekly": 16,
            "ordinaryAreas": 7,
            "ordinaryFrames": 175,
        },
        "nativeSoloObserved": False,
    }
    data = json.dumps(report, indent=2) + "\n"
    (out / "stage.json").write_text(data)
    (stage_receipt or (ev / "RESULTS.json")).write_text(data)
    print(
        geometry["frames"],
        geometry["activeFrames"],
        geometry["maximumPaintedFraction"],
        stage["sha256"],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("stage", "work", "out"):
        p.add_argument(n, type=Path)
    p.add_argument("--stage-receipt", type=Path)
    a = p.parse_args()
    verify(a.stage, a.work, a.out, a.stage_receipt)
