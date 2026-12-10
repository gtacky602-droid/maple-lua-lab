"""Drive actual packed selector and jump callbacks for every recommended weekly/extreme fight."""

from argparse import ArgumentParser
from pathlib import Path
import json, hashlib, re
from PIL import Image, ImageDraw
from audit_capitano_close_timing import packed_runtime
from measure_canopy_native_cleanup import to_image


def weekly_move(w):
    c = w.cast
    if not c:
        return None
    move = c.move
    return (
        c.key or c.id or (move if isinstance(move, str) else move.id if move else None)
    )


def run(gil, registry, out):
    ctx, vm = packed_runtime(gil, gil.parent, gil.stem)
    kb = vm.globals().events
    C = ctx.C
    rows = json.loads(registry.read_bytes())["cases"]
    sheet = Image.new("RGB", (960, 6 * 113), "#141622")
    caption = ImageDraw.Draw(sheet)
    receipt = []
    for i, row in enumerate(rows, 1):
        kb.KeyboardDropKeyDown()
        index, s = ctx.bossCaptureState()
        assert (
            index == i
            and s.story.node == row["node"]
            and s.progression.level == row["level"]
            and s.active == 1
            and s.actors[2].hp == 0
        )
        hero = s.actors[1]
        start_hp = hero.hp
        key = None
        for t in range(901):
            if row["kind"] == "weekly":
                w, spec = C.currentWeeklyBoss(s)
                assert (
                    w
                    and spec.id == row["id"]
                    and spec.entity == row["entity"]
                    and spec.level == row["level"]
                )
                key = weekly_move(w)
            else:
                r = s.endgameRun
                assert (
                    r.match == row["id"]
                    and r.rules.id == "extreme"
                    and r.rules.level == row["level"]
                )
                if row["id"] == "beidou":
                    key = "guard" if r.boss.phase == "guard" else None
                else:
                    for ev in s.events.values():
                        m = re.match(
                            "^stygian:" + row["id"] + r":([A-Z]{2}\d{2})(?:$|:)",
                            ev.kind,
                        )
                        if m:
                            key = m[1]
                            break
            if key:
                break
            C.step(s, 1 / 60, vm.table())
        assert key, (i, row["id"])
        frame = C.frame(s, "sprite", "h64c32")
        boss = frame.weeklyBoss or frame.endgameRun
        assert (boss.id or boss.match) == row["id"]
        runs, width = ctx.fitForeground(frame, 5504)
        pic = to_image(ctx.raster(frame, width, width * 9 // 16), width)
        px = (i - 1) % 4 * 240
        py = (i - 1) // 4 * 113
        sheet.paste(
            pic.crop((0, 140, 960, 540)).resize((240, 100)).convert("RGB"),
            (px, py + 13),
        )
        caption.text(
            (px + 2, py), f"{i:02d} {row['controller']} / {key} / Lv{row['level']}"
        )
        y = hero.y
        kb.KeyboardJumpKeyDown()
        jump = []
        for n in range(1, 7):
            ctx.update(1 / 60)
            jump.append(round(hero.y - y, 3))
        kb.KeyboardJumpKeyUp()
        moved = next((n for n, dy in enumerate(jump, 1) if dy < -0.1), None)
        receipt.append(
            dict(
                number=i,
                id=row["id"],
                node=s.story.node,
                kind=row["kind"],
                level=s.progression.level,
                mode=row["mode"],
                name=boss.name,
                move=key,
                label=boss.label or boss.hint,
                firstMoveTick=t,
                hp=[start_hp, hero.hp],
                relativeJumpY=jump,
                firstVerticalTick=moved,
                renderWidth=width,
                foregroundRectangles=len(runs),
            )
        )
    buttons = vm.globals().buttons
    buttons.Preset.click()
    index, retried = ctx.bossCaptureState()
    assert index == 23 and retried.t == 0 and retried.endgameRun.match == rows[-1]["id"]
    kb.KeyboardDropKeyDown()
    assert ctx.bossCaptureState()[0] == 1
    out.mkdir(parents=True, exist_ok=True)
    sheet.save(out / "opening-sheet.png", optimize=True)
    report = dict(
        stage=gil.stem,
        sha256=hashlib.sha256(gil.read_bytes()).hexdigest(),
        environment="embedded Lua + mock native events/compositor, local runtime",
        nativeClientObserved=False,
        distinct=len({r["id"] for r in receipt}),
        cases=receipt,
    )
    (out / "openings.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(
        report["distinct"],
        [(r["number"], r["move"], r["firstVerticalTick"]) for r in receipt],
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    for n in ["gil", "registry", "out"]:
        p.add_argument(n, type=Path)
    a = p.parse_args()
    run(a.gil, a.registry, a.out)
