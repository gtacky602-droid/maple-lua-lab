"""Compare colors, rendered onset pixels and stage transitions, and attach receipt hashes of all 18 archived battles."""

import argparse, gzip, hashlib, json, collections
from pathlib import Path
from PIL import Image, ImageDraw


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def archive(path):
    with gzip.open(path) as stream:
        return json.load(stream)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("old", type=Path)
    p.add_argument("new", type=Path)
    p.add_argument("history", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    report = {}
    refs = []
    for runtime in ["web", "native"]:
        before = a.old.with_name(a.old.name + "-" + runtime)
        after = a.new.with_name(a.new.name + "-" + runtime)
        b = read(before / "summary.json")
        n = read(after / "summary.json")
        assert (
            b["traceSha256"] == n["traceSha256"]
            and b["castFrames"] == n["castFrames"] == 3870
        )
        assert b["transitionRows"] == n["transitionRows"] == 48
        colors = archive(after / "colors.json.gz")
        onsets = {r[1]: r[4] for r in n["frames"] if r[0] == "LW04" and r[1] in [4, 66]}
        assert all(v["visible"] > 0 for group in onsets.values() for v in group)
        assert not any(v[4] for v in colors if v[0] == "LW02")
        assert len(onsets[4]) == 2 and len(onsets[66]) == 3
        # Sixty real simulation samples for each third of the return stitch, both facings.
        for side in [-1, 1]:
            for start, key in [(4, "#dc424b"), (4, "#f4e7ce"), (66, "#8c303b")]:
                visible_ticks = [
                    row[3]
                    for row in colors
                    if row[0] == "LW04"
                    and row[1] == side
                    and row[2] == 0
                    and start <= row[3] < start + 60
                    and row[5].get(key, 0) > 0
                ]
                assert visible_ticks == list(range(start, start + 60)), (
                    runtime,
                    side,
                    key,
                )
        report[runtime] = {
            "before": b,
            "after": n,
            "lw04OnsetPixels": onsets,
            "minOnsetPixels": min(
                v["visible"] for group in onsets.values() for v in group
            ),
            "maxFitted": max(v[3] for v in n["frames"]),
        }
        refs.append(n["traceSha256"])
    assert refs[0] == refs[1]
    for f in sorted(a.history.glob("*.json.gz")):
        raw = archive(f)
        r = raw["result"]
        cause = r.get("deathCause") or {}
        last = cause.get("lastObservedHurt") or cause
        report.setdefault("historicalTrials", []).append(
            dict(
                seed=r["seed"],
                skill=r["skill"],
                gear=r["gear"],
                party=r["party"],
                decisionTicks=r["decisionTicks"],
                outcome=r["outcome"],
                seconds=r["elapsedTicks"] / 60,
                lastMove=last.get("sourceSkill"),
                lastDamage=last.get("amount"),
                warningTicks=60,
                leadAfterWorstPollingTicks=60 - (r["decisionTicks"] - 1) - 5,
                sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
            )
        )
    assert len(report["historicalTrials"]) == 18
    atlas = Image.new("RGB", (810 * 2, 4 * 225), "#252c39")
    draw = ImageDraw.Draw(atlas)
    for row, t in enumerate([4, 64, 66, 126]):
        for col, key in enumerate([a.old, a.new]):
            path = key.with_name(key.name + "-native") / f"LW04-{t}.png"
            atlas.paste(Image.open(path), (810 * col, row * 225 + 23))
            draw.text(
                (810 * col + 6, row * 225 + 5),
                f"{['R505', 'R506'][col]} / LW04 / tick {t}",
                fill="white",
            )
    atlas.save(a.out / "loom-comparison.png")
    (a.out / "comparison.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf8"
    )


if __name__ == "__main__":
    main()
