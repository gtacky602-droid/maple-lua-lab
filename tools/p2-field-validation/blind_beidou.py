"""Freeze predictions for the 20 unseen wait-walk runs, then open the new results separately."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from statistics import mean
import calibrate_beidou as model

ROOT = model.ROOT
DIR = ROOT / "evidence/p2-beidou-calibration"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seed(i):
    value = hashlib.sha256(
        f"maple-boss-benchmark:{7244183 + i}".encode("ascii")
    ).digest()
    return 1 + int.from_bytes(value[:8], "big") % 2147483646


def freeze(path):
    frozen = json.loads((DIR / "results.json").read_bytes())
    spec = json.loads((ROOT / "content/stygian-matches.json").read_bytes())["matches"][
        "beidou"
    ]
    # Only the first ten pre-existing wait-walk trials are ever read here.
    rows = []
    with gzip.open(path) as stream:
        for _ in range(10):
            row = json.loads(next(stream))
            assert row["gameBuild"].startswith("37dd35fd")
            rows.append(row["result"])
    assert [r["seed"] for r in rows] == [seed(i) for i in range(10)]
    baseline = frozen["wait-walk"]
    cal = model.fit(
        [r for r in rows if r["seed"] in baseline["training_seeds"]],
        spec["timing"]["baitedLock"],
    )
    for r in baseline["heldout"]:
        assert model.forecast(r["seed"], cal, spec) == r["adjusted"]
    predictions = [
        dict(seed=seed(i), predicted=model.forecast(seed(i), cal, spec))
        for i in range(10, 30)
    ]
    return dict(
        calibration_sha256=sha(DIR / "results.json"),
        model_sha256=sha(Path(model.__file__)),
        seed_scope="Unseen for wait-walk; the same seeds have stock-policy observations.",
        rows=predictions,
    )


def score(path):
    pred = json.loads((DIR / "blind-predictions.json").read_bytes())
    actual = model.load_runs(path)
    assert len(actual) == 30 and [r["seed"] for r in actual] == [
        seed(i) for i in range(30)
    ]
    rows = []
    for p, a in zip(pred["rows"], actual[10:], strict=True):
        assert p["seed"] == a["seed"]
        rows.append(dict(**p, observed=model.observed(a)))
    keys = ("seconds", "boss_hp", "dps", "hero_hp", "ally_hp")
    return dict(
        source_sha256=sha(path),
        predictions_sha256=sha(DIR / "blind-predictions.json"),
        rows=rows,
        observed=model.summary([r["observed"] for r in rows]),
        predicted=model.summary([r["predicted"] for r in rows]),
        mean_absolute_error={
            k: mean(abs(r["predicted"][k] - r["observed"][k]) for r in rows)
            for k in keys
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("freeze", "score"))
    p.add_argument("traces", type=Path)
    args = p.parse_args()
    results = (freeze if args.mode == "freeze" else score)(args.traces)
    out = DIR / (
        "blind-predictions.json" if args.mode == "freeze" else "blind-results.json"
    )
    payload = json.dumps(results, indent=2) + "\n"
    if out.exists() and out.read_text() != payload:
        raise ValueError("Existing receipt differs; keep the original artifact")
    out.write_text(payload, encoding="utf8")
