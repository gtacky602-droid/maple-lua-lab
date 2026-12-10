"""Bind per-eye contacts, controls, all frames and regressions to the actual GIL."""

from argparse import ArgumentParser
import gzip
import hashlib
import json
from pathlib import Path


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def record(stage, work, out):
    name = "MAPLE_R488"
    e = stage / "evidence"
    build = read(e / (name + "-build.json"))
    doctor = read(e / "container.json")
    assert (
        build["stage"] == name
        and build["baseStage"] == "MAPLE_R487"
        and build["loadTier"] == "high"
        and build["readbackScripts"] == 57
    )
    assert (
        build["changedScripts"] == ["MapleLogic010"]
        and sha(stage / (name + ".gil")) == build["sha256"] == doctor["sha256"]
    )
    assert (
        doctor["valid"]
        and not doctor["issues"]
        and {
            p.stem: sha(p)
            for p in (stage / "work" / name / "work/readback").glob("*.lua")
        }
        == build["scriptHashes"]
    )
    for kind, n in [("field", 50), ("weekly", 16)]:
        rs = read(e / name / (kind + "-regression") / "summary.json")
        assert len(rs) == n and all(v["status"] == "passed" for v in rs.values())
    ordinary = read(e / name / "ordinary-regression.json")
    assert (
        len(ordinary["areas"]) == 7
        and ordinary["matchingFrames"] == 175
        and not ordinary["differences"]
    )
    channels = ["web", "r484", "new-web", "candidate", "r488"]
    data = {k: read(work / ("raiden-eye-" + k) / "summary.json") for k in channels}
    cases = {}
    old_max = {}
    for key, current in data["r488"].items():
        ls = {}
        for k in channels:
            base = work / ("raiden-eye-" + k)
            rs = json.loads(gzip.decompress((base / (key + ".json.gz")).read_bytes()))
            assert len(rs) == current["frames"] == 480
            assert (base / (key + "-frames.png")).stat().st_size > 1000
            ls[k] = rs
        for i in range(480):
            ref = ls["r484"][i][1]
            assert all(ls[k][i][1] == ref for k in channels)
            actual = {r[0] for r in ref}
            for k in ("new-web", "candidate", "r488"):
                assert set(ls[k][i][3]) == actual
            assert ls["candidate"][i] == ls["r488"][i]
            if 360 <= i < 372:
                assert actual == ({1, 2, 3} if ".triple" in key else {1})
            else:
                assert not actual
        for k in ("new-web", "candidate", "r488"):
            assert (
                data[k][key]["failedTicks"]
                == data[k][key]["maxMissingPx"]
                == data[k][key]["maxExtraPx"]
                == 0
            )
        for k in ("web", "r484"):
            assert (
                data[k][key]["failedTicks"] == 12 and data[k][key]["maxMissingPx"] > 0
            )
            old_max[k] = max(old_max.get(k, 0), data[k][key]["maxMissingPx"])
        cases[key] = {
            "frames": 480,
            "failedTicks": [],
            "reveal": 60,
            "activeWindow": [360, 372],
            "independentEyesPerActiveTick": 3 if ".triple" in key else 1,
        }
    inputs = [
        read(work / ("raiden-eyes-" + ch + ".json")) for ch in ("web", "r484", "r488")
    ]
    assert inputs[0] == inputs[1] == inputs[2] and len(inputs[0]) == 262
    rows = inputs[0]
    moves = [r for r in rows if r["mode"] == "walk"]
    objects = [r for r in rows if r["mode"] == "break"]
    idle = [r for r in rows if r["mode"] == "idle"]
    assert len(moves) == 204 and all(not r["hits"] for r in moves)
    assert len(objects) == 24 and all(
        not r["hits"] and r["charges"][-1][1] == 0 for r in objects
    )
    outside = sum(not r["hits"] for r in idle)
    assert 0 < outside < len(idle)
    summary = dict(
        stage={k: v for k, v in build.items() if k != "scriptHashes"},
        geometry={
            "cases": 4,
            "failedFrames": 0,
            "totalFrames": 1920,
            "activeFrames": 48,
            "baselineMaxMissingPerEyePx": old_max,
        },
        input={
            "total": 262,
            "walkingSafe": 204,
            "breakSafe": 24,
            "idleHits": len(idle) - outside,
            "idleSafe": outside,
            "observedCue": 60,
            "impact": 360,
        },
        regressions={
            "field": 50,
            "weekly": 16,
            "ordinaryAreas": 7,
            "ordinaryFrames": 175,
        },
        nativeSoloObserved=False,
    )
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps({"cases": cases}, indent=2) + "\n")
    text = json.dumps(summary, indent=2) + "\n"
    (out / "stage.json").write_text(text)
    (e / "RESULTS.json").write_text(text)
    print(build["sha256"], summary["geometry"], summary["input"])


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("stage", "work", "evidence"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    record(a.stage, a.work, a.evidence)
