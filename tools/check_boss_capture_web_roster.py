"""Compare the shared Web benchmark's roster to the QA list, then replay all starts in Web Lua."""

import argparse, json
from pathlib import Path
from measure_web_boss_combat import roster
from runtime import runtime, ROOT


def run(work, out):
    registered = json.loads((work / "cases.json").read_bytes())["cases"]
    web = {r["bossId"]: r for r in roster()}
    assert (
        set(web) == {r["id"] for r in registered} and len(web) == len(registered) == 23
    )
    vm, core = runtime()
    stub = vm.eval(
        "function()local label={};function label:GetChild()return self end;return {owner={object=label}}end"
    )()
    source = (work / "cases.lua").read_text(encoding="utf8") + (
        ROOT / "native/boss-solo-capture.lua"
    ).read_text(encoding="utf8")
    vm.execute(
        "return function(ctx,C) local s;local input,held,hud={},{},{};local function redraw()end;local function guide()end;"
        + source
        + " end"
    )(stub, core)
    proof = []
    for i, r in enumerate(registered, 1):
        ref = web[r["id"]]
        assert all(ref[k] == r[k] for k in ("node", "level", "kind", "entity"))
        stub.bossCaptureSelect(i)
        index, s = stub.bossCaptureState()
        assert (
            index == i
            and s.progression.level == r["level"]
            and s.story.node == r["node"]
        )
        core.step(s, 1 / 60, vm.table())
        f = core.frame(s, "rect", "standard")
        ident = f.weeklyBoss.id if r["kind"] == "weekly" else f.endgameRun.match
        assert ident == r["id"]
        proof.append(
            dict(id=ident, level=r["level"], node=s.story.node, mode=ref["mode"])
        )
    out.write_text(
        json.dumps(
            dict(
                channel="local shared Web Lua runtime and benchmark roster", cases=proof
            ),
            indent=2,
        )
        + "\n"
    )
    print(len(proof), "Web starts")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    run(a.work, a.out)
