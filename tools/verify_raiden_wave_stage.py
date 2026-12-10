"""Verify R492 from its GIL, independent fronts and delayed input replays."""

from argparse import ArgumentParser
from pathlib import Path
import gzip, hashlib, json


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run(stage, work, out):
    ev = stage / "evidence"
    name = "MAPLE_R492"
    build = read(ev / (name + "-build.json"))
    doctor = read(ev / "container.json")
    assert (
        build["baseStage"] == "MAPLE_R491"
        and build["loadTier"] == "high"
        and build["readbackScripts"] == 57
    )
    assert (
        build["changedScripts"] == ["MapleLogic010"]
        and build["sha256"] == doctor["sha256"] == sha(stage / (name + ".gil"))
        and doctor["valid"]
    )
    assert build["scriptHashes"] == {
        p.stem: sha(p) for p in (stage / "work" / name / "work/readback").glob("*.lua")
    }
    for k, n in [("field", 50), ("weekly", 16)]:
        data = read(ev / name / (k + "-regression") / "summary.json")
        assert len(data) == n and all(v["status"] == "passed" for v in data.values())
    ordinary = read(ev / name / "ordinary-regression.json")
    assert (
        ordinary["matchingFrames"] == 175
        and len(ordinary["areas"]) == 7
        and not ordinary["differences"]
    )
    channels = ["old-web", "r488", "web-closed", "overlay-closed", "r492"]
    results = {
        k: read(work / ("raiden-wave-geometry-" + k) / "summary.json")["cases"]
        for k in channels
    }
    accepted = results["r492"]
    for case, current in accepted.items():
        paired = {
            k: json.loads(
                gzip.decompress(
                    (
                        work / ("raiden-wave-geometry-" + k) / (case + ".json.gz")
                    ).read_bytes()
                )
            )
            for k in channels
        }
        assert all(len(rows) == 600 for rows in paired.values())
        for i in range(600):
            assert all(
                rows[i][1] == paired["old-web"][i][1] for rows in paired.values()
            )
            assert paired["r492"][i] == paired["overlay-closed"][i]
            assert paired["r492"][i][3] == paired["web-closed"][i][3]
        for k in ("old-web", "r488"):
            assert results[k][case]["failedTicks"] and results[k][case][
                "postWarningStarts"
            ] == {"240": [84, 354], "480": [174, 354], "720": [264, 354]}
        for k in channels[2:]:
            row = results[k][case]
            assert (
                row["failedTicks"] == []
                and row["maxMissingPx"] == row["maxExtraPx"] == 0
            )
            assert row["postWarningStarts"] == {
                "240": [60, 330],
                "480": [150, 330],
                "720": [240, 330],
            }
        assert len(current["projectiles"]) == 12
    controls = {}
    for cond in ["six", "floor"]:
        before, new, actual = [
            read(work / f"raiden-wave-{k}-{cond}.json") for k in ["old", "new", "r492"]
        ]
        assert actual == new

        def outcome(rows):
            goal = {(r["x"], r["r"], r["d"]) for r in rows if r["route"] != "idle"}
            safe = {
                (r["x"], r["r"], r["d"])
                for r in rows
                if r["route"] != "idle" and not r["hits"]
            }
            return len(safe), len(goal)

        assert [(r["x"], r["hits"]) for r in before if r["route"] == "idle"] == [
            (r["x"], r["hits"]) for r in new if r["route"] == "idle"
        ]
        a, total = outcome(before)
        b, _ = outcome(actual)
        assert a < total == b
        controls[cond] = dict(
            oldSafe=a,
            newSafe=b,
            cells=total,
            trials=len(actual),
            stationaryHit=sum(bool(r["hits"]) for r in actual if r["route"] == "idle"),
            startsWithoutUpper=sorted(
                {
                    r["x"]
                    for r in actual
                    if r["route"] == "stay" and not r["hits"] and not r["usedUpper"]
                }
            ),
        )
    budget = read(ev / "foreground.json")
    assert (
        budget["frames"] == 600
        and budget["minimumWidth"] == 640
        and budget["maxRectangles"] <= 5504
    )
    assert [budget["closestJump"][str(i)]["damage"] for i in (113, 114, 115, 116)] == [
        0,
        0,
        12,
        12,
    ]
    report = {
        "stage": {k: v for k, v in build.items() if k != "scriptHashes"},
        "geometry": {
            "cases": 2,
            "failedFrames": 0,
            "frames": 1200,
            "frontsPerCast": 12,
            "activeFramesPerCast": accepted["WR12-L"]["activeFrames"],
            "oldFailedFramesPerFacing": len(results["r488"]["WR12-L"]["failedTicks"]),
        },
        "controls": controls,
        "foreground": budget,
        "regressions": {
            "field": 50,
            "weekly": 16,
            "ordinaryAreas": 7,
            "ordinaryFrames": 175,
        },
        "nativeSoloObserved": False,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps({"cases": accepted}, indent=2) + "\n")
    text = json.dumps(report, indent=2) + "\n"
    (out / "stage.json").write_text(text)
    (ev / "RESULTS.json").write_text(text)
    print(build["sha256"], controls)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for k in ("stage", "work", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    run(a.stage, a.work, a.out)
