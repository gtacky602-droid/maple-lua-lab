"""Verify the three native Notice replays and the packaged R482 evidence."""

import argparse
import hashlib
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(root, samples, photos):
    baseline, parent, current = [
        read(samples / f"r{n}-harbor.json") for n in (480, 481, 482)
    ]
    assert (
        baseline == parent and current.keys() == baseline.keys() and len(current) == 28
    )
    assert baseline["delivery accepted"]["target"] == "liyue-loading-yard"
    assert baseline["return to repair shop"]["target"] == "liyue-loading-yard"
    assert baseline["caravan accepted"]["target"] == "liyue-quarry-post"
    required = {
        "delivery accepted": ["鍋→料理屋", "器→器の店"],
        "pot delivered": ["器→器の店"],
        "only wheel missing": ["港外", "車輪の荷箱"],
        "yard guard": ["見張りを倒して"],
        "wheel on platform": ["足場", "Z"],
        "wheel picked up": ["港へ戻る", "車輪→荷車の修理屋"],
        "return to repair shop": ["車輪→荷車の修理屋"],
        "delivery report": ["報告"],
        "all three carried": ["鍋→", "器→", "車輪→"],
        "wheel delivered first": ["鍋→", "器→"],
        "caravan accepted": ["川沿い", "山腹の桟道", "一方"],
        "find cart-ruts": ["荷車跡", "Z"],
        "find rest-tag": ["荷札", "Z"],
        "meet caravan": ["商隊", "Z"],
        "guard remains": ["奥の見張り"],
        "return by lift": ["昇降台", "北斗に報告"],
        "caravan report": ["報告"],
    }
    for k, parts in required.items():
        assert all(p in current[k]["notice"] for p in parts), (k, current[k])
    for k in ("cart-ruts", "rest-tag"):
        assert (
            "詰所" in current["found " + k]["notice"]
            and current["found " + k]["nearby"] is None
        )
        assert "桟道" in current["harbor after " + k]["notice"]
    assert (
        "鍋" not in current["pot delivered"]["notice"]
        and "車輪" not in current["wheel delivered first"]["notice"]
    )
    for k in ("wheel on platform", "find cart-ruts", "find rest-tag", "meet caravan"):
        assert not parent[k]["nearby"] and current[k]["nearby"].startswith("Z　")
    assert all(
        current[k]["nearby"] is None for k in ("wheel picked up", "guard remains")
    )
    assert current["caravan complete"] == parent["caravan complete"]
    ev = root / "evidence"
    stage = "MAPLE_R482"
    build = read(ev / (stage + "-build.json"))
    doctor = read(ev / "container.json")
    assert (
        build["baseStage"] == "MAPLE_R481"
        and build["loadTier"] == "high"
        and build["changedScripts"] == ["MapleView"]
    )
    assert (
        doctor["valid"]
        and not doctor["issues"]
        and sha(root / (stage + ".gil")) == build["sha256"] == doctor["sha256"]
    )
    hashes = {
        p.stem: sha(p) for p in (root / "work" / stage / "work/readback").glob("*.lua")
    }
    assert len(hashes) == 57 and hashes == build["scriptHashes"]
    tests = {}
    for k, n in (("field", 50), ("weekly", 16)):
        rows = read(ev / stage / (k + "-regression") / "summary.json")
        assert len(rows) == n and all(v["status"] == "passed" for v in rows.values())
        tests[k] = n
    ordinary = read(ev / stage / "ordinary-regression.json")
    assert (
        len(ordinary["areas"]) == 7
        and ordinary["matchingFrames"] == 175
        and not ordinary["differences"]
    )
    tests["ordinary"] = {"areas": 7, "matchingFrames": 175}
    routes = root / "work/harbor-routes/evidence"
    source_images = {}
    for stamp in ["1426", "1429", "1437", "1444", "1445"]:
        (p,) = photos.glob(stamp + "-*.png")
        source_images[p.name] = sha(p)
    return {
        "stage": {k: v for k, v in build.items() if k != "scriptHashes"},
        "regressions": tests,
        "r454Screenshots": source_images,
        "r482NativeSoloObserved": False,
        "noticeSamplesPerStage": len(current),
        "r481EqualsR480": True,
        "deliveryOrdersViaZPerStage": 6,
        "baseline": baseline,
        "candidate": current,
        "ordinaryControls": {
            f"M0{i}": read(routes / f"liyue-m0{i}-lua.json") for i in (1, 2)
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("stage_dir", "samples", "r454_photos", "output"):
        p.add_argument(arg, type=Path)
    a = p.parse_args()
    data = verify(a.stage_dir, a.samples, a.r454_photos)
    a.output.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(data["stage"]["sha256"], data["noticeSamplesPerStage"], data["regressions"])
