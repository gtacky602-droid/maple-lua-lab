"""Replay harbor progression tests using the packed Lua core."""

import argparse
import json
from pathlib import Path
from unittest.mock import patch

from check_native_cave_guidance import ROOT, open_stage


def run(directory, stage, output, include_quarry_wharf=False):
    import runtime
    import quest_entry_test_support

    ctx, lua = open_stage(directory, stage)
    output.mkdir(parents=True, exist_ok=True)
    for name in ["work", "evidence", "content"]:
        (output / name).mkdir(exist_ok=True)
    graph = ROOT / "content/story-graph.json"
    (output / "content" / graph.name).write_bytes(graph.read_bytes())
    def packed_entry(core, state, selected, node, expected):
        # The compact native atlas shows the location but omits the Web enemy preview.
        # Enter the field with a copy of the actual save and count the enemies it spawns.
        if selected.fieldEnemyCount is not None:
            web_entry(core, state, selected, node, expected)
        assert len(core.enemySpawns[node]) == 4
        checkpoint = lua.table_from(runtime.native(core.checkpoint(state)), recursive=True)
        restored = core.restore(checkpoint)
        core.enterStoryNode(restored, node)
        assert restored.story.node == node
        counts = dict.fromkeys(expected, 0)
        for enemy in restored.enemies.values():
            counts[enemy.art] += 1
        assert counts == expected, (node, counts, expected)

    web_entry = quest_entry_test_support.check_composition
    with (
        patch.object(runtime, "runtime", return_value=(lua, ctx.C)),
        patch.object(runtime, "ROOT", output),
        patch.object(quest_entry_test_support, "check_composition", packed_entry),
    ):
        scripts = ["test_liyue_m01.py", "test_liyue_m02.py"]
        if include_quarry_wharf:
            scripts.extend(["test_liyue_m03.py", "test_liyue_s01.py"])
        for script in scripts:
            p = ROOT / script
            exec(
                compile(p.read_bytes(), str(p), "exec"),
                {"__name__": "__main__", "__file__": str(p)},
            )
    print(json.loads((output / "evidence/liyue-m02-lua.json").read_bytes())["routes"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("stage")
    p.add_argument("out", type=Path)
    p.add_argument("--include-quarry-wharf", action="store_true",
                   help="Also play the quarry finale and both versions of Beidou's quest.")
    args = p.parse_args()
    run(args.directory, args.stage, args.out, args.include_quarry_wharf)
