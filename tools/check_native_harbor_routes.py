"""Replay the existing two harbor progression tests using the packed Lua core."""

import argparse
import json
from pathlib import Path
from unittest.mock import patch

from check_native_cave_guidance import ROOT, open_stage


def run(directory, stage, output):
    import runtime

    ctx, lua = open_stage(directory, stage)
    output.mkdir(parents=True, exist_ok=True)
    for name in ["work", "evidence", "content"]:
        (output / name).mkdir(exist_ok=True)
    graph = ROOT / "content/story-graph.json"
    (output / "content" / graph.name).write_bytes(graph.read_bytes())
    with (
        patch.object(runtime, "runtime", return_value=(lua, ctx.C)),
        patch.object(runtime, "ROOT", output),
    ):
        for script in ["test_liyue_m01.py", "test_liyue_m02.py"]:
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
    args = p.parse_args()
    run(args.directory, args.stage, args.out)
