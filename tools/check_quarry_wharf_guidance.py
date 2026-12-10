"""Exercise the native quest Notice, nearby prompts and progress on two Liyue routes."""
import argparse
import json
from pathlib import Path

from check_native_cave_guidance import open_stage


def measure(directory, stage):
    ctx, lua = open_stage(directory, stage)
    upvalue = lua.eval("""function(fn, key)
        for i=1,255 do
            local name,value=debug.getupvalue(fn,i)
            if name==key then return value end
            if not name then break end
        end
        error(key)
    end""")
    redraw = upvalue(ctx.update, "redraw")
    quest_text = upvalue(redraw, "questText")
    lua.execute("archiveHooks.Maple_ArchiveLoaded('',{0,0})")
    ctx.update(3.2)
    s = ctx.state()[0]
    ctx.C.action(s, "story_start")
    controls = lua.globals().buttons
    controls.Quests.click()
    cases = {}

    def select(qid):
        q = next(q for q in ctx.refs[78].quests.values() if q.id == qid)
        for _ in range(len(ctx.refs[78].quests)):
            redraw()
            if ctx.hud.questName == q.name:
                return q
            controls.Next.click()
        raise AssertionError(qid)

    def snapshot(label, node=None, at=None):
        if node is not None:
            ctx.C.enterStoryNode(s, node)
        if at is not None:
            actor = s.actors[s.active]
            actor.x, actor.y = at.x, at.y
        redraw()
        ctx.hud.arrivalUntil = 0
        redraw()
        notice = ctx.owner.object.GetChild(ctx.owner.object, "Notice").text
        assert notice == quest_text(), (label, notice)
        cases[label] = dict(notice=notice, nearby=ctx.hud.Arrival.text if ctx.hud.Arrival.visible else None)

    def interact():
        events = lua.globals().events
        events.KeyboardCraftspersonKey12Down()
        events.KeyboardCraftspersonKey12Up()

    harbor, quarry = "liyue-harbor", "liyue-quarry-post"
    q = select("liyue-market-opening")
    progress = lua.table(status="active", count=0)
    s.story.quests[q.id] = progress
    snapshot("market-harbor", harbor)
    snapshot("market-quarry", quarry)
    snapshot("latch", q.target, q.rail.release)
    interact()
    assert s.railTrip and s.railTrip.release
    snapshot("cart-to-junction")
    for _ in range(150):
        ctx.update(1/60)
    assert progress.count == 1 and not s.railTrip
    snapshot("keeper")
    # The separate normal-controls route exercises defeating this guard from full HP.
    progress.count = 2
    snapshot("dispatch", q.target, q.rail.dispatch)
    interact()
    assert s.railTrip and not s.railTrip.release
    snapshot("cart-to-market")
    for _ in range(200):
        ctx.update(1/60)
    assert progress.count == 3 and not s.railTrip
    snapshot("market-return")
    snapshot("market-report", harbor)
    controls.Use.click()
    assert progress.status == "complete"
    snapshot("market-complete")

    q = select("beidou-join")
    state = lua.table(status="active", count=0, recovered=lua.table())
    s.story.quests[q.id] = state
    snapshot("crux-harbor", harbor)
    snapshot("crux-wrong-field", q.target)
    wharf = q.recovery.node
    cargo = list(q.cargo.values())
    snapshot("crux-first", wharf, cargo[0])
    for i, item in enumerate(cargo):
        # Address each of the three collection flags, independent of collection order.
        state.count, state.recovered = 1, lua.table_from({item.id:True})
        snapshot("collected-"+item.id, wharf, cargo[(i+1)%len(cargo)])
    state.count = 3
    state.recovered = lua.table_from({item.id:True for item in cargo})
    snapshot("crux-retreat", wharf)
    state.count = 4
    snapshot("crux-return")
    snapshot("crux-report", harbor)
    controls.Use.click()
    assert state.status == "complete"
    snapshot("crux-joined")
    state.status, state.count, state.recovered = "active", 1, None
    snapshot("legacy-harbor", harbor)
    snapshot("legacy-rock-field", q.target)
    return cases


def verify(before, after):
    assert before.keys() == after.keys()
    requirements = {
        "market-harbor": ("昇降台", "上段"),
        "market-quarry": ("詰所の上段",),
        "latch": ("留め具", "Z"),
        "cart-to-junction": ("走行中",),
        "keeper": ("番人を倒す",),
        "dispatch": ("レバー", "送り出す"),
        "cart-to-market": ("搬送中",),
        "crux-harbor": ("南十字の荷受け場",),
        "crux-wrong-field": ("南十字の荷受け場",),
        "crux-first": ("桟橋の樽", "岩場の木箱", "足場の帆布"),
        "crux-retreat": ("帰りの桟橋",),
    }
    for label, parts in requirements.items():
        assert all(p in after[label]["notice"] for p in parts), (label, after[label])
    assert "岩間の狩場" in before["crux-harbor"]["notice"]
    assert "留め具" in before["keeper"]["notice"] and "留め具" not in after["keeper"]["notice"]
    for item_id, name in [("pier","桟橋の樽"),("rocks","岩場の木箱"),("ledge","足場の帆布")]:
        assert name not in after["collected-"+item_id]["notice"]
    assert after["latch"]["nearby"].startswith("Z") and after["dispatch"]["nearby"].startswith("Z")
    assert "見張り" in after["crux-first"]["nearby"]
    for label in ("market-return","market-report","market-complete","crux-return","crux-report",
                  "crux-joined","legacy-harbor","legacy-rock-field"):
        assert before[label] == after[label], (label,before[label],after[label])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("stage")
    parser.add_argument("output", type=Path)
    parser.add_argument("--previous", type=Path)
    opts = parser.parse_args()
    samples = measure(opts.directory, opts.stage)
    opts.output.parent.mkdir(parents=True, exist_ok=True)
    opts.output.write_text(json.dumps(samples, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    if opts.previous:
        verify(json.loads(opts.previous.read_bytes()), samples)
    print(f"{opts.stage}: {len(samples)} native quest notice samples")
