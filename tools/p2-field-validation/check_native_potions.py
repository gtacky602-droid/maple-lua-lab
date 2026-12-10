"""Exercise unchanged R500 drink/swap/restore functions with an official-schema checkpoint."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("outputs", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    root = a.outputs.resolve()
    stage = root / "maple-native-r500-watchtower-body"
    sys.path.insert(0, str(root / "maple-native-r393-companion-ai"))
    import verify_readback as h

    h.GIL = stage / "MAPLE_R500.gil"
    h.ROOT = stage / "work/MAPLE_R500"
    driver = h.OLD_HARNESS / "verify.py"
    original = Path.read_text

    def expose(path, *args, **kwargs):
        text = original(path, *args, **kwargs)
        if path != driver:
            return text
        embedded = "archive=ArchiveClient(ctx.owner,ArchiveCodec,ArchiveText"
        hooks = "ctx.qaCapture=function() archive.update=function()end;archive.isReady=function()return true end;archive.save=function(v)ctx.qaSaved=v end;saveAt=0 end;ctx.qaRestore=restoreCheckpoint;ctx.qaDrink=drink;ctx.qaSwap=function()held.swap=false;swapParty()end;ctx.qaStock=function()return potionCounts.small,potionCounts.large end;"
        marker = "        code=code.replace(b'ctx.start=start;'"
        assert text.count(marker) == 1
        text = text.replace(
            marker,
            "        code=code.replace("
            + repr(embedded.encode())
            + ","
            + repr((hooks + embedded).encode())
            + ")\n"
            + marker,
        )
        stub = "function script:RegisterServerSignalHandler() end;function script:UnregisterServerSignalHandler() end;function game.ServerSignal() local m={} function m:AddInt() end function m:AddIntList() end function m:AddString() end function m:SendSignal() end return m end"
        return text.replace(
            "ctx=lua.eval(", "lua.execute(" + repr(stub) + ")\nctx=lua.eval("
        )

    with patch.object(Path, "read_text", expose):
        ctx, lua = h.load()
    ctx.start()
    save = root / "maple-native-r402-save/work/max-inventory-ground-native-lv80.json"
    checkpoint = json.loads(save.read_bytes())
    assert checkpoint["story"]["quests"]["amber-join"]["status"] == "complete"
    assert ctx.qaRestore(lua.table_from(checkpoint, recursive=True))
    s = ctx.state()[0]
    s.active = 1
    s.swap = 0
    s.paused = False
    first, second = s.actors[1], s.actors[2]
    first.hp = second.hp = 1
    rows = []

    def record(case):
        rows.append(
            dict(
                case=case,
                active=s.active,
                hp=[first.hp, second.hp],
                maxHP=[first.maxhp, second.maxhp],
                stock=list(ctx.qaStock()),
            )
        )

    record("restored checkpoint")
    ctx.qaDrink("small")
    record("small: traveler active")
    assert second.hp == 1 and first.hp == min(first.maxhp, 1 + (first.maxhp + 3) // 4)
    ctx.qaSwap()
    assert s.active == 2
    ctx.qaDrink("large")
    record("large: companion active")
    assert (
        len(rows) == 3
        and second.hp == min(second.maxhp, 1 + (second.maxhp + 1) // 2)
        and first.hp == rows[-2]["hp"][0]
    )
    second.hp = second.maxhp
    stock = ctx.qaStock()
    ctx.qaDrink("small")
    record("full HP: no consumption")
    assert ctx.qaStock() == stock
    second.hp = 0
    ctx.qaDrink("large")
    record("down: no revival")
    assert ctx.qaStock() == stock and second.hp == 0
    second.hp = 1
    s.paused = True
    ctx.qaDrink("large")
    record("paused: no consumption")
    assert ctx.qaStock() == stock and second.hp == 1
    s.paused = False
    ctx.qaCapture()
    ctx.update(1 / 60)
    saved = ctx.qaSaved
    assert (saved.nativeOptions.small, saved.nativeOptions.large) == (11, 5)
    assert ctx.qaRestore(saved)
    s = ctx.state()[0]
    first, second = s.actors[1], s.actors[2]
    record("post-use archive payload restored: counts 11/5")
    assert ctx.qaStock() == (11, 5)
    checkpoint["nativeOptions"]["small"] = 0
    assert ctx.qaRestore(lua.table_from(checkpoint, recursive=True))
    s = ctx.state()[0]
    first, second = s.actors[1], s.actors[2]
    s.active = 1
    first.hp = 1
    ctx.qaDrink("small")
    record("restored empty small stock: no heal")
    assert first.hp == 1 and ctx.qaStock()[0] == 0
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    a.out.write_text(
        json.dumps(
            dict(
                gil_sha256=sha(h.GIL),
                checkpoint=save.name,
                checkpoint_sha256=sha(save),
                checks=rows,
            ),
            indent=2,
        )
        + "\n",
        encoding="utf8",
    )


if __name__ == "__main__":
    main()
