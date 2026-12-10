"""Compare packed controls, targeting and final images for the two warning designs."""

import argparse, gzip, json
from pathlib import Path
from PIL import Image, ImageDraw

p = argparse.ArgumentParser()
p.add_argument("single", type=Path)
p.add_argument("two_stage", type=Path)
p.add_argument("out", type=Path)
a = p.parse_args()
a.out.mkdir(parents=True, exist_ok=True)


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


base = read(a.single / "parent.json")
single = read(a.single / "candidate.json")
final = read(a.two_stage / "candidate.json")


def rows(folder, prefix):
    with gzip.open(folder / (prefix + "-rows.json.gz")) as stream:
        return json.load(stream)


def idle(rows):
    return {(v["id"], v["x"], v["platform"]): v["hits"] for v in rows if v["still"]}


before = idle(rows(a.single, "parent"))
after = idle(rows(a.two_stage, "candidate"))
assert len(before) == 20 and before == after
assert sorted(v["safe"] for v in final["summary"].values()) == [10] * 12
assert base["tracking"] == final["tracking"]
changed = [
    dict(original=o, candidate=n)
    for o, n in zip(base["tracking"], single["tracking"])
    if o != n
]
summary = {
    "staticPathsWithIdenticalHPAndTicks": len(before),
    "trackedInputsMatchingParent": len(base["tracking"]),
    "differentTargetsEarlyLock": len(changed),
    "singleLockChanged": changed,
    "parent": base["summary"],
    "singleLock": single["summary"],
    "twoStage": final["summary"],
}
(a.out / "comparison.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
atlas = Image.new("RGB", (1920, 3 * 223), "#202534")
d = ImageDraw.Draw(atlas)
for row, (move, t, old) in enumerate(
    [("WA08", 26, 60), ("WA09", 71, 72), ("WA09", 72, 72)]
):
    middle = ("candidate", 71, a.single) if row == 1 else ("parent", old, a.single)
    for col, (typ, tick, loc, title) in enumerate(
        [
            ("parent", t, a.single, "R501"),
            (*middle, "early lock trial" if row == 1 else "R501 original lock"),
            ("candidate", t, a.two_stage, "R502"),
        ]
    ):
        name = loc / (typ + "-" + move + "-" + str(tick) + ".png")
        if not name.exists():
            raise FileNotFoundError(name)
        im = Image.open(name)
        atlas.paste(im, (640 * col, row * 223 + 23))
        d.text(
            (640 * col + 8, row * 223 + 5),
            f"{move} / {title} / tick {tick}",
            fill="white",
        )
atlas.save(a.out / "contact.png")
