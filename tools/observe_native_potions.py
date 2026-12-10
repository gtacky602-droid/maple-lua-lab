"""Exercise the packed MapleView potion bindings with a fresh archive response."""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import patch


def observe(gil):
    outputs = gil.parent.parent
    sys.path.insert(0, str(outputs / "maple-native-r393-companion-ai"))
    import verify_readback as harness

    harness.GIL = gil
    harness.ROOT = gil.parent / "work" / gil.stem
    readback = harness.ROOT / "work/readback"
    blob = gil.read_bytes()
    mods = list(readback.glob("*.lua"))
    assert len(mods) == 57 and all(blob.count(m.read_bytes()) == 1 for m in mods)
    driver = harness.OLD_HARNESS / "verify.py"
    source = Path.read_text
    stubs = """archiveHooks={}
function script:RegisterServerSignalHandler(k,f) archiveHooks[k]=f end
function script:UnregisterServerSignalHandler(k) archiveHooks[k]=nil end
function game.ServerSignal(name)
 local m={} function m:AddInt()end function m:AddIntList()end
 function m:AddString()end function m:SendSignal()end return m end"""

    def inject(p, *args, **kwargs):
        text = source(p, *args, **kwargs)
        if p == driver:
            assert text.count("ctx=lua.eval(") == 1
            return text.replace(
                "ctx=lua.eval(", f"lua.execute({stubs!r})\nctx=lua.eval("
            )
        return text

    with patch.object(Path, "read_text", inject):
        ctx, vm = harness.load()
    vm.execute("archiveHooks.Maple_ArchiveLoaded('',{0,0})")
    s = ctx.state()[0]
    actor = s.actors[s.active]
    buttons = vm.globals().events
    rows = []
    # Read closed-over counters for observation only. Every consumption goes
    # through the existing Down/Up handlers, including attempts at zero stock.
    stock = vm.eval("""function(fn)
       local seen={}
       local function find(f)
         if seen[f] then return end; seen[f]=true
         for i=1,100 do
           local k,v=debug.getupvalue(f,i); if not k then break end
           if k=='potionCounts' then return v end
           if type(v)=='function' then local r=find(v); if r then return r end end
         end
       end
       return find(fn)
    end""")(buttons.KeyboardCraftspersonKey41Down)
    assert (stock.small, stock.large) == (12, 6)
    natural = actor.maxhp

    def press(kind, hp, maximum, expected, consumed):
        actor.maxhp, actor.hp = maximum, hp
        key = "KeyboardCraftspersonKey" + ("41" if kind == "small" else "40")
        before = stock[kind]
        buttons[key + "Down"]()
        buttons[key + "Up"]()
        assert (actor.hp, stock[kind]) == (expected, before - consumed), (
            kind,
            hp,
            maximum,
            actor.hp,
            stock[kind],
        )
        rows.append(
            {
                "kind": kind,
                "maxHp": maximum,
                "beforeHp": hp,
                "afterHp": actor.hp,
                "stockBefore": before,
                "stockAfter": stock[kind],
                "key": key,
            }
        )

    from math import ceil

    for kind, fraction in (("small", 0.25), ("large", 0.5)):
        press(kind, 1, natural, 1 + ceil(natural * fraction), 1)
        press(kind, 1, 141, 1 + ceil(141 * fraction), 1)
        press(kind, 140, 141, 141, 1)
        press(kind, 141, 141, 141, 0)
        press(kind, 0, 141, 0, 0)
        while stock[kind]:
            press(kind, 1, 141, 1 + ceil(141 * fraction), 1)
        press(kind, 1, 141, 1, 0)
    return {
        "stage": gil.stem,
        "sha256": hashlib.sha256(blob).hexdigest(),
        "modules": 57,
        "method": "Packed Lua with mocked engine and empty archive signal; fixture sets HP before each actual key press.",
        "naturalStartingMaxHp": natural,
        "freshStock": {"small": 12, "large": 6},
        "rows": rows,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("gil", type=Path)
    ap.add_argument("out", type=Path)
    a = ap.parse_args()
    report = observe(a.gil)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(report["naturalStartingMaxHp"], len(report["rows"]))
