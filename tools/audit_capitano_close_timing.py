"""Search only cast timing, holding HP, moves, standard inputs and collision constant."""

import argparse
from contextlib import ExitStack
from unittest.mock import patch
from pathlib import Path
import sys
import audit_boss_reaction_routes as base_audit
import audit_moon_captain_inputs as movement
import json
from audit_moon_captain_inputs import CONDITIONS, C, ROOT, cue_boxes, setup, step
from audit_boss_reaction_routes import L

BASE = {
    "CP01": (36, 12, 126, 72, [(36, 42), (54, 60)]),
    "CP02": (51, 24, 204, 129, [(51, 57), (75, 81), (123, 129)]),
}
OFFSETS = (-80, 80, -40, 40, -20, 20)


def replay(key, first, lock, offset, reaction, delay, route, live=False):
    def prepare(w):
        nonlocal orig, prior
        spec = w.spec
        prior = spec.moves[key]
        orig = spec
        base, _, total, recovery, windows = BASE[key]
        shift = first - base
        card = L.table_from(dict(prior.items()))
        card.lock, card.total, card.recovery = lock, total + shift, recovery + shift
        card.windows = L.table_from(
            [[a + shift, b + shift] for a, b in windows], recursive=True
        )
        if key == "CP02":
            card.lateTell = 90 + shift
        spec.moves[key] = card

    orig = prior = None
    s, w, a = setup(key, offset=offset, prepare=None if live else prepare)
    if not live:
        orig.moves[key] = prior
    cast = w.cast
    assert (
        cast.t == 0
        and cue_boxes(s, False)
        and cast.data.lock == lock
        and cast.data.windows[1][1] == first
    )
    hits = []
    due = reaction + delay
    start = a.hp
    dodge = max(due, first - 6)
    for t in range(cast.data.total):
        if not w.cast or w.cast.key != key:
            break
        walk = route != "idle" and t >= due
        if route == "dodge" and t == dodge:
            C.action(s, "dodge")
        before = a.hp
        step(s, right=walk and offset < 0, left=walk and offset > 0)
        if a.hp < before:
            hits.append([t + 1, before - a.hp, round(a.x, 2)])
    return {
        "key": key,
        "first": first,
        "lock": lock,
        "offset": offset,
        "reaction": reaction,
        "input": delay,
        "route": route,
        "dodgeAt": dodge if route == "dodge" else None,
        "hits": hits,
        "hpBefore": start,
        "hpAfter": a.hp,
    }


def verify(source, output):
    cases = []
    boundaries = []
    for key, (first, lock, *_) in BASE.items():
        for route, ground in [("walk", 75), ("dodge", 55)]:
            for tick in range(first, ground):
                # A single legal failing start disproves success for all six starts.
                row = replay(key, tick, lock, -80, 24, 30, route)
                assert row["hits"], (key, tick, route)
                boundaries.append(row)
        for variant, active, live in [
            ("before", first, False),
            ("selected", 75, True),
            ("dodge_bound", 55, False),
        ]:
            for offset in OFFSETS:
                idle = replay(key, active, lock, offset, 0, 0, "idle", live)
                assert idle["hits"]
                cases.append(dict(version=variant, **idle))
                for r, d in CONDITIONS:
                    route = "dodge" if variant == "dodge_bound" else "walk"
                    row = replay(key, active, lock, offset, r, d, route, live)
                    if variant != "before":
                        assert not row["hits"], row
                    cases.append(dict(version=variant, **row))
    result = dict(
        source=source,
        decision="First active at 75 for CP01 and CP02; locks unchanged.",
        starts=OFFSETS,
        cases=cases,
        shorterTimingCounterexamples=boundaries,
    )
    output.write_text(
        json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf8",
    )


def capture_frames(ctx, folder):
    from PIL import Image, ImageDraw
    from measure_canopy_native_cleanup import to_image

    panel = Image.new("RGB", (960, 4 * 168), "#232735")
    titles = ImageDraw.Draw(panel)
    results = []
    for index, (key, offset) in enumerate(
        (key, offset) for key in BASE for offset in (-80, 80)
    ):
        s, w, a = setup(key, offset)
        sample = [0, w.cast.data.lock, 75]
        row = []
        for tick in range(76):
            if tick in sample:
                frame = ctx.C.frame(s, "sprite", "h64c32")
                raster = ctx.raster(frame, 640, 360)
                shot = to_image(raster, 640)
                x = round(w.boss.x - s.camera)
                shot = shot.crop((x - 160, 342, x + 160, 494)).convert("RGB")
                panel.paste(shot, (320 * sample.index(tick), 168 * index + 16))
                titles.text(
                    (320 * sample.index(tick) + 2, 168 * index),
                    f"{key}  start {offset:+}px  t{tick}  HP {a.hp}",
                    fill="white",
                )
                row.append(
                    dict(
                        tick=tick,
                        hp=a.hp,
                        foregroundRectangles=len(raster),
                        warningAreas=len(frame.endgameRun.areas),
                    )
                )
            if tick < 75:
                step(s)
        assert row[-1]["hp"] < row[0]["hp"]
        results.append(dict(move=key, offset=offset, samples=row))
    panel.save(folder / "close-compositor.png")
    (folder / "close-compositor.json").write_text(json.dumps(results, indent=2) + "\n")


def packed_runtime(gil, readback, stage):
    # The established mock starts all original embedded R465 modules; it adds
    # test-only state access. All executable script byte strings are verified first.
    harness_root = gil.parent.parent / "maple-native-r393-companion-ai"
    sys.path.insert(0, str(harness_root))
    import verify_readback as h

    h.GIL = readback / (stage + ".gil")
    h.ROOT = readback / "work" / stage
    modules = list((h.ROOT / "work/readback").glob("*.lua"))
    container = h.GIL.read_bytes()
    assert len(modules) == 57 and all(
        container.count(p.read_bytes()) == 1 for p in modules
    )
    driver = h.OLD_HARNESS / "verify.py"
    original = Path.read_text

    def signals(p, *args, **kwargs):
        text = original(p, *args, **kwargs)
        if p == driver:
            stub = "function script:RegisterServerSignalHandler() end;function script:UnregisterServerSignalHandler() end;function game.ServerSignal() local m={} function m:AddInt() end function m:AddIntList() end function m:AddString() end function m:SendSignal() end return m end"
            text = text.replace(
                "ctx=lua.eval(", "lua.execute(" + repr(stub) + ")\nctx=lua.eval("
            )
        return text

    with patch.object(Path, "read_text", signals):
        ctx, lua = h.load()
    return ctx, lua


def packed(gil, out, readback, stage="CP_CLOSE_TIMING_TEST", captures=False):
    ctx, lua = packed_runtime(gil, readback, stage)
    with ExitStack() as stack:
        core = ctx.C
        for module, name, value in [
            (base_audit, "L", lua),
            (base_audit, "C", core),
            (base_audit, "empty", lua.table()),
            (movement, "C", core),
            (sys.modules[__name__], "L", lua),
            (sys.modules[__name__], "C", core),
        ]:
            stack.enter_context(patch.object(module, name, value))
        rows = []
        for key, (_, lock, *_) in BASE.items():
            for offset in OFFSETS:
                for r, d, route in [(0, 0, "idle")] + [
                    (r, d, "walk") for r, d in CONDITIONS
                ]:
                    row = replay(key, 75, lock, offset, r, d, route, True)
                    assert bool(row["hits"]) == (route == "idle"), row
                    rows.append(row)
        out.write_text(json.dumps(rows, separators=(",", ":")) + "\n")
        if captures:
            capture_frames(ctx, out.parent)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--baseline-gil", type=Path)
    p.add_argument("--readback", type=Path)
    p.add_argument("--stage", default="CP_CLOSE_TIMING_TEST")
    p.add_argument("--captures", action="store_true")
    args = p.parse_args()
    if args.readback:
        packed(
            args.baseline_gil.resolve(),
            args.output,
            args.readback.resolve(),
            args.stage,
            args.captures,
        )
    else:
        verify("maple-lua-lab", args.output)
