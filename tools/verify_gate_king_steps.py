"""Check gate WT01 output from the old GIL, Web candidate and final validated GIL."""

import json, hashlib, gzip
from argparse import ArgumentParser
from pathlib import Path


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_gate_stage(stage, name, parent):
    folder = stage / "evidence"
    build = read(folder / (name + "-build.json"))
    assert build["stage"] == name and build["baseStage"] == parent
    assert (
        build["changedScripts"] == ["MapleLogic011"]
        and build["loadTier"] == "high"
        and build["readbackScripts"] == 57
    )
    doctor = read(folder / "container.json")
    assert (
        doctor["valid"]
        and digest(stage / (name + ".gil")) == doctor["sha256"] == build["sha256"]
    )
    scripts = {
        p.stem: digest(p)
        for p in (stage / "work" / name / "work/readback").glob("*.lua")
    }
    assert scripts == build["scriptHashes"]
    for group, n in [("field", 50), ("weekly", 16)]:
        results = read(folder / name / (group + "-regression") / "summary.json")
        assert len(results) == n and all(
            r["status"] == "passed" for r in results.values()
        )
    ordinary = read(folder / name / "ordinary-regression.json")
    assert (
        ordinary["matchingFrames"] == 175
        and len(ordinary["areas"]) == 7
        and not ordinary["differences"]
    )
    return build


def main(stage, work, evidence):
    folder = stage / "evidence"
    build = verify_gate_stage(stage, "MAPLE_R496", "MAPLE_R495")
    prev = read(work / "old-steps.json")
    assert prev == read(work / "old-web-steps.json")
    game = read(work / "r496-steps.json")
    assert game == read(work / "web-steps.json")
    idle = lambda data: [r["hits"] for r in data["cells"] if r["idle"]]
    assert idle(game) == idle(prev) == [[[72, 31], [132, 31], [204, 31]]] * 9
    summary = {}
    for group, total, old_safe in [("cells", 54, 27), ("floor", 89, 0)]:
        success = lambda d: sum(not r["hits"] for r in d[group])
        assert success(prev) == old_safe and success(game) == total
        summary[group] = dict(was=old_safe, now=total, total=total)
    assert [(r["action"], r["hits"]) for r in game["lateJumpControl"]] == [
        (66, []),
        (67, [[72, 31]]),
        (126, []),
        (127, [[132, 31]]),
        (194, []),
        (195, [[204, 31]]),
    ]
    geometry = read(work / "r496-geometry/summary.json")
    for case, m in geometry["cases"].items():
        assert m["activeFrames"] == 24 and len(m["contactProbes"]) == 30
        assert not m["failedTicks"] and m["maxMissing"] == m["maxExtra"] == 0
        unpack = lambda rev: json.loads(
            gzip.decompress(
                (work / (rev + "-geometry") / (case + ".json.gz")).read_bytes()
            )
        )
        old, web, new = (unpack(rev) for rev in ["old", "web", "r496"])
        assert old == unpack("old-web")
        assert len(old) == len(new) == len(web) == 300 and new == web
        assert all(a[1] == b[1] for a, b in zip(old, new))
        assert sum(bool(a[-2] or a[-1]) for a in old) == 24
    screen = read(folder / "foreground.json")
    assert (
        screen["frames"] == 300
        and screen["width"] == 640
        and screen["maxRectangles"] <= 5504
    )
    for i, t in enumerate((12, 72, 140), 1):
        counts = screen["visibleDotPixels"][str(t)]
        assert len(counts) == i and min(counts) > 0
    report = dict(
        stage={k: v for k, v in build.items() if k != "scriptHashes"},
        geometry=dict(cases=2, failedFrames=0, frames=600, contactProbes=60),
        inputs=summary,
        staticThreeHits=9,
        foreground=screen,
        field=50,
        weekly=16,
        ordinaryFrames=175,
        nativeSoloObserved=False,
    )
    evidence.mkdir(exist_ok=True, parents=True)
    (evidence / "results.json").write_text(json.dumps(geometry, indent=2) + "\n")
    for dest in [evidence / "stage.json", folder / "RESULTS.json"]:
        dest.write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for n in ("stage", "work", "evidence"):
        p.add_argument(n, type=Path)
    a = p.parse_args()
    main(a.stage, a.work, a.evidence)
