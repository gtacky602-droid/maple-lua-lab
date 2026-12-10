"""Dispatch R499's real potion inputs to the same Lua state as P2 Web combat."""

import argparse
import json
import sys
from hashlib import sha256
from pathlib import Path

from measure_p2_chapter import SEEDS, trial, write


def fragment(text, start, end):
    assert text.count(start) == text.count(end) == 1
    return text[text.index(start) : text.index(end)]


def load_native_inputs(gil, lua):
    blob = gil.read_bytes()
    modules = list((gil.parent / "work" / gil.stem / "work/readback").glob("*.lua"))
    assert len(modules) == 57 and all(blob.count(p.read_bytes()) == 1 for p in modules)
    view = next(p for p in modules if p.name == "MapleView.lua")
    source = view.read_text(encoding="utf8")
    blocks = [
        fragment(source, "local potionCounts=", "local function investigate()"),
        fragment(source, "local function bind(event,fn)", "local function guide()"),
        fragment(source, "local function once(stem,fn)", "local function jump()"),
        fragment(
            source,
            "once('KeyboardCraftspersonKey41',",
            "once('KeyboardSwitchToWalkOrRunKey',",
        ),
    ]
    # Adapt the engine event bus and ready archive interface only. The verbatim
    # native code below binds the keys, debounces input, owns stock and calls
    # C.healActor directly on the active P2 actor.
    bus = """return function(s,C)
      local workshop=false
      local archive={isReady=function()return true end}
      local events={}
      local ctx={owner={object={AddKeyEventListener=function(self,k,f)events[k]=f end}}}
      local Enum={KeyEventType=setmetatable({}, {__index=function(_,k)return k end})}
    """
    bind = lua.execute(bus + "\n".join(blocks) + "\nreturn events,potionCounts end")
    return bind, {
        "stage": gil.stem,
        "stageSha256": sha256(blob).hexdigest(),
        "modules": len(modules),
        "viewSha256": sha256(view.read_bytes()).hexdigest(),
        "fragmentSha256": [sha256(b.encode()).hexdigest() for b in blocks],
    }


KEYS = {"small": "KeyboardCraftspersonKey41", "large": "KeyboardCraftspersonKey40"}


def press(buttons, kind):
    key = KEYS[kind]
    buttons[key + "Down"]()
    buttons[key + "Up"]()


def parity(core, bind, reference):
    s = core.new(16)
    core.action(s, "story_start")
    buttons, stock = bind(s, core)
    actor = s.actors[s.active]
    for row in reference["rows"]:
        kind = row["kind"]
        actor.maxhp, actor.hp = row["maxHp"], row["beforeHp"]
        assert stock[kind] == row["stockBefore"]
        press(buttons, kind)
        assert (actor.hp, stock[kind]) == (row["afterHp"], row["stockAfter"])
    return len(reference["rows"])


class PotionInputs:
    def __init__(self, bind, core):
        self.bind = bind
        self.core = core
        self.next_allowed = 0
        self.log = []

    def __call__(self, tick, s):
        if tick == 0:
            self.buttons, self.stock = self.bind(s, self.core)
            assert (self.stock.small, self.stock.large) == (12, 6)
        if tick < self.next_allowed:
            return
        actor = s.actors[s.active]
        if actor.hp <= 0 or actor.hp >= 0.35 * actor.maxhp:
            return
        kind = "small" if self.stock.small > 0 else "large"
        if self.stock[kind] <= 0:
            return
        old_hp, old_stock = actor.hp, self.stock[kind]
        press(self.buttons, kind)
        assert self.stock[kind] == old_stock - 1 and actor.hp > old_hp
        self.log.append(
            {
                "tick": tick,
                "actor": s.active,
                "kind": kind,
                "beforeHp": old_hp,
                "afterHp": actor.hp,
                "maxHp": actor.maxhp,
                "remaining": self.stock[kind],
            }
        )
        self.next_allowed = tick + 24


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("experiment", type=Path)
    ap.add_argument("gil", type=Path)
    ap.add_argument("evidence", type=Path)
    ap.add_argument("out", type=Path)
    a = ap.parse_args()
    sys.path.insert(0, str(a.experiment.resolve()))
    from runtime import native, runtime

    def data(name):
        return json.loads((a.evidence / name).read_bytes())

    lua, core = runtime(p2_trial=True)
    lua.execute(
        Path(__file__)
        .with_name("observe_chapter_contact.lua")
        .read_text(encoding="utf8")
    )(core)
    reference = data("native-potions.json")
    bind, metadata = load_native_inputs(a.gil, lua)
    assert metadata["stageSha256"] == reference["sha256"]
    metadata["matchingPackedKeyObservations"] = parity(core, bind, reference)
    saved = data("earned-lv16.json")
    baseline = data("web-controls.json")["rows"] + data("ordinary-retreat.json")["rows"]
    rows = []
    for seed in SEEDS:
        for skill, position in (("beginner", "close"), ("average", "retreat")):
            pair = {"seed": seed, "skill": skill, "position": position}
            for consume in (False, True):
                driver = PotionInputs(bind, core) if consume else None
                r = trial(
                    core,
                    lua,
                    saved,
                    seed,
                    4,
                    "duo",
                    skill,
                    native,
                    position,
                    potions=driver,
                )
                if not consume:
                    assert r in baseline
                pair["withPotions" if consume else "control"] = {
                    "combat": r,
                    "consumed": (
                        {
                            "small": 12 - driver.stock.small,
                            "large": 6 - driver.stock.large,
                        }
                        if consume
                        else {"small": 0, "large": 0}
                    ),
                    "inputs": driver.log if driver else [],
                }
            rows.append(pair)
            print(
                seed,
                skill,
                pair["control"]["combat"]["result"],
                r["result"],
                r["seconds"],
                pair["withPotions"]["consumed"],
                flush=True,
            )
    write(
        a.out,
        {
            "engine": "R499 packed MapleView keys and potion logic + P2 Web combat; diagnostic host",
            "nativeSource": metadata,
            "policy": "Active living actor below 35%; small first, large after stock exhausted; look every 12 ticks, wait 24 ticks between accepted presses. No added attack lock.",
            "rows": rows,
        },
    )


if __name__ == "__main__":
    main()
