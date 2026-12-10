"""Time one chapter-boss frame and its packed Lua foreground compositor on this host."""

import argparse
import json
import platform
from pathlib import Path
from time import perf_counter_ns

import numpy as np
from measure_canopy_native_cleanup import startup


def run(gil, indexed, layers, out):
    engines = [startup(gil, p) for p in (None, indexed, layers)]
    names = ("shipped", "indexed", "guardedLayers")
    draws = []
    empties = []
    for ctx, lua, state in engines:
        state.paused = False
        state.holdAllyFire = True
        state.actors[1].x, state.actors[2].x = 812, 732
        draws.append(
            lua.eval("""function(ctx,s)
          local f=ctx.C.frame(s,'sprite','h64c32')
          local rects,width=ctx.fitForeground(f,5504)
          return f.fieldBoss.chapterBossPose, width, #rects, s.rectAuditBody.count
        end""")
        )
        empties.append(lua.table())
    reached = {}
    for tick in range(1100):
        ctx, _, state = engines[0]
        pose = ctx.C.frame(state, "sprite", "h64c32").fieldBoss.chapterBossPose
        if pose not in reached:
            samples = {name: [] for name in names}
            current = {}
            for trial in range(39):
                for j in range(len(names)):
                    i = (trial + j) % len(names)
                    ctx, _, state = engines[i]
                    t = perf_counter_ns()
                    result = draws[i](ctx, state)
                    dt = perf_counter_ns() - t
                    assert result[0] == pose and len(result) == 4
                    current[names[i]] = list(result[1:])
                    if trial >= 6:
                        samples[names[i]].append(round(dt / 1e6, 4))
            reached[pose] = {
                "tick": tick,
                "variants": {
                    name: {
                        "width": current[name][0],
                        "foregroundRectangles": current[name][1],
                        "bodyRectangles": current[name][2],
                        "medianMs": round(float(np.median(samples[name])), 3),
                        "p95Ms": round(float(np.percentile(samples[name], 95)), 3),
                        "samplesMs": samples[name],
                    }
                    for name in names
                },
            }
            if len(reached) == 6:
                break
        for i, (ctx, _, state) in enumerate(engines):
            ctx.C.step(state, 1 / 60, empties[i])
    assert len(reached) == 6
    info = {
        "runtime": "packed R454 C.frame and fitForeground, local Lupa, no native UI submission",
        "machine": platform.processor(),
        "python": platform.python_version(),
        "trialsPerPose": 33,
        "variantsOrder": "rotating per trial after six warmups",
        "poses": reached,
    }
    out.write_text(json.dumps(info, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("gil", "indexed", "layers", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.gil.resolve(), args.indexed, args.layers, args.out)
