"""Check true actor hit events at both sides of each real arm-window boundary."""

from argparse import ArgumentParser
import json
from pathlib import Path
import audit_boss_reaction_routes as engine
from audit_raiden_arm_inputs import KEYS, setup
from audit_capitano_close_timing import packed_runtime
from audit_packed_roar import ROOT


def run(vm, core, controller):
    results = []
    for key in KEYS:
        for x in (365, 595):
            s, w, spec, a = setup(core, key, x)
            cast = w.cast
            for idx, win in cast.move.windows.items():
                impact = win[1]
                while cast.t < impact - 1:
                    controller.finish(s, w, spec, 1 / 60)
                f = vm.table(draws=vm.table(), weeklyBoss=vm.table())
                controller.observe(f, s, w, spec, "rect", "standard")
                b = next(
                    b for b in f.weeklyBoss.warnings.values() if b.starts == impact
                )
                mid = (b.lo + b.hi) / 2
                low = b.y + 6
                high = b.y - b.h
                sample = [
                    ("middle", mid, (high + low) / 2, True),
                    ("left", b.lo, b.y, True),
                    ("right", b.hi, b.y, True),
                    ("above", mid, high - 0.1, False),
                    ("below", mid, low + 0.1, False),
                    ("top", mid, high, True),
                    ("bottom", mid, low, True),
                    ("outside-left", b.lo - 0.1, b.y, False),
                    ("outside-right", b.hi + 0.1, b.y, False),
                ]
                for point, px, py, hits in sample:
                    cast.t = impact - 1
                    cast.hit[idx] = None
                    a.x, a.y, a.inv, a.hp = px, py, 0, 100
                    controller.finish(s, w, spec, 1 / 60)
                    actual = 100 - a.hp
                    assert (actual > 0) == hits, (key, x, idx, point, actual)
                    results.append(
                        [key, x, idx, impact, point, round(px, 3), round(py, 3), actual]
                    )
                a.x, a.y = x, 480
    return results


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    a = p.parse_args()
    if a.packed:
        ctx, vm = packed_runtime(a.packed, a.packed.parent, a.packed.stem)
        core = engine.C = ctx.C
        engine.L, engine.empty = vm, vm.table()
        installer = ctx.modules["weekly-raiden"]()
    else:
        vm, core = engine.L, engine.C
        installer = vm.execute((ROOT / "weekly-raiden.lua").read_bytes())
    private = vm.eval("function(C)return setmetatable({},{__index=C})end")(core)
    rows = run(vm, core, installer(private))
    a.out.write_text(json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf8")
    print(len(rows), "boundary hits and controls")
