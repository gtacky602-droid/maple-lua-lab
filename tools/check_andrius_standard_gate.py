"""Check both sides of the Lv24 wolf trial gate using the public F action."""

import argparse
import json
import sys
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("game", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    sys.path.insert(0, str(a.game.resolve()))
    from experience import LEVELS
    from runtime import runtime

    lua, core = runtime()
    rows = []
    for lv in (23, 24):
        s = core.new(16)
        core.action(s, "story_start")
        core.grantExp(s, LEVELS[lv - 1]["maple_reference_total_exp_to_reach"], "quest")
        core.enterStoryNode(s, "mond-road")
        left = lua.table_from({"left": True})
        right = lua.table_from({"right": True})
        for _ in range(900):
            h = s.actors[1]
            if abs(h.x - 940) < 5:
                break
            core.step(s, 1 / 60, right if h.x < 940 else left)
        frame = core.frame(s)
        gate = frame.storyNearbyPortal
        assert (
            gate
            and gate.to == "andrius-wolf-ring"
            and bool(gate.available) == (lv == 24)
        )
        entrance_x = h.x
        core.action(s, "story_nearby_portal")
        assert s.story.node == ("andrius-wolf-ring" if lv == 24 else "mond-road")
        rows.append(
            {
                "level": lv,
                "approachX": entrance_x,
                "gate": gate.to,
                "available": bool(gate.available),
                "resultNode": s.story.node,
            }
        )
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
