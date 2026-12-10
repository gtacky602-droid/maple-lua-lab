"""Compare WT08, WT13 and WT15 independently across old, Web and packed Lua."""

from argparse import ArgumentParser
from pathlib import Path
import gzip, json
from verify_gate_king_steps import read, verify_gate_stage


def check(stage, work, evidence):
    build = verify_gate_stage(stage, "MAPLE_R498", "MAPLE_R497")
    results = {}
    by_move = {}
    total_frames = 0
    for key, old_inputs, old_floor, old_contacts, ncontacts in [
        ("WT08", 84, 89, 48, 48),
        ("WT13", 81, 71, 34, 36),
        ("WT15", 84, 89, 24, 24),
    ]:
        paths = {
            channel: work / ("rings-" + channel) / key
            for channel in ("old", "web", "r498")
        }
        files = lambda name: {k: read(p / name) for k, p in paths.items()}
        geometry = files("summary.json")
        inputs = files("inputs.json")
        contact = files("contacts.json")
        assert inputs["web"] == inputs["r498"] and contact["web"] == contact["r498"]
        actor = {}
        for group, was, total in [("cells", old_inputs, 84), ("floor", old_floor, 89)]:
            count = lambda data: sum(
                not r["hits"] and not r["idle"] for r in data[group]
            )
            idle = lambda data: [r["hits"] for r in data[group] if r["idle"]]
            assert count(inputs["old"]) == was and count(inputs["r498"]) == total
            assert idle(inputs["old"]) == idle(inputs["r498"])
            actor[group] = dict(
                old=was,
                accepted=total,
                total=total,
                stationaryHit=sum(bool(h) for h in idle(inputs["r498"])),
                stationaryTrials=len(idle(inputs["r498"])),
            )
        isolated = lambda rows: sum(
            not r["hits"] and r["action"] is not None for r in rows
        )
        assert (
            isolated(contact["old"]) == old_contacts
            and isolated(contact["r498"]) == ncontacts
        )
        assert all(
            (len(r["hits"]) == 1 and r["hits"][0][1] == 31)
            if r["action"] is None
            else not r["hits"]
            for r in contact["r498"]
        )
        probes = 0
        frames = 0
        for case, item in geometry["r498"]["cases"].items():
            parsed = {
                rev: json.loads(gzip.decompress((p / (case + ".json.gz")).read_bytes()))
                for rev, p in paths.items()
            }
            assert parsed["r498"] == parsed["web"]
            assert len(parsed["old"]) == len(parsed["r498"]) == item["frames"]
            assert all(
                len(row) == 7 and len(row[1]) == len(row[6]) for row in parsed["old"]
            )
            assert all(a[1] == b[1] for a, b in zip(parsed["old"], parsed["r498"]))
            assert (
                item["failedTicks"] == []
                and item["activeFrames"] == 24
                and not (item["maxExtra"] or item["maxMissing"])
            )
            assert all(
                len(row[1]) == len(row[6]) and all(m == e == 0 for m, e in row[6])
                for row in parsed["r498"]
            )
            assert len(geometry["old"]["cases"][case]["failedTicks"]) == 24
            probes += len(item["contactProbes"])
            frames += item["frames"]
            results[case] = item
        render = read(paths["r498"] / "foreground.json")
        assert (
            len(render["ticks"]) == 12
            and all(w > 0 for w in render["widths"])
            and render["maxRectangles"] <= 5504
        )
        for v in render["visibleDotPixels"].values():
            assert v and min(v) > 0
        actor["isolatedLanes"] = dict(
            old=old_contacts,
            accepted=ncontacts,
            total=ncontacts,
            stationaryHits=sum(r["action"] is None for r in contact["r498"]),
        )
        by_move[key] = dict(
            inputs=actor, frames=frames, contactProbes=probes, foreground=render
        )
        total_frames += frames
    receipt = dict(
        stage={k: v for k, v in build.items() if k != "scriptHashes"},
        geometry=dict(cases=6, frames=total_frames, failedFrames=0),
        moves=by_move,
        field=50,
        weekly=16,
        ordinaryFrames=175,
        nativeSoloObserved=False,
    )
    evidence.mkdir(exist_ok=True, parents=True)
    (evidence / "results.json").write_text(
        json.dumps(dict(cases=results), indent=2) + "\n"
    )
    for dst in (evidence / "stage.json", stage / "evidence/RESULTS.json"):
        dst.write_text(json.dumps(receipt, indent=2) + "\n")
    print(
        build["sha256"],
        total_frames,
        [(k, v["inputs"]["floor"]) for k, v in by_move.items()],
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for n in ("stage", "work", "evidence"):
        p.add_argument(n, type=Path)
    a = p.parse_args()
    check(a.stage, a.work, a.evidence)
