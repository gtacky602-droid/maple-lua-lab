"""Check the ingredient Notice against native collection and cooking controls."""
import argparse
from itertools import permutations
import json
from pathlib import Path

from check_native_cave_guidance import open_stage


def measure(directory, stage, check):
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
    step = upvalue(upvalue(redraw, "questText"), "questStep")
    lua.execute("archiveHooks.Maple_ArchiveLoaded('',{0,0})")
    ctx.update(3.2)
    s = ctx.state()[0]
    ctx.C.action(s, "story_start")
    buttons = lua.globals().buttons
    buttons.Quests.click()
    q = next(q for q in ctx.refs[78].quests.values() if q.id == "liyue-harbor-meal")
    for _ in range(len(ctx.refs[78].quests)):
        redraw()
        if ctx.hud.questName == q.name:
            break
        buttons.Next.click()
    assert ctx.hud.questName == q.name
    items = list(q.cooking.ingredients.values())
    assert [item.id for item in items] == ["fish", "herb", "mushroom"]
    records = []

    def capture(label, node, item=None):
        ctx.C.enterStoryNode(s, node)
        if item:
            actor = s.actors[s.active]
            actor.x, actor.y = item.x, item.y
        redraw()
        ctx.hud.arrivalUntil = 0
        redraw()
        notice = ctx.owner.object.GetChild(ctx.owner.object, "Notice").text
        action, target, *_ = step()
        entry = dict(case=label, node=node, action=action, target=target, notice=notice,
                     nearby=ctx.hud.Arrival.text if ctx.hud.Arrival.visible else None)
        records.append(entry)
        return entry

    def collect():
        events = lua.globals().events
        events.KeyboardCraftspersonKey12Down()
        events.KeyboardCraftspersonKey12Up()

    # For every possible order test the local hint, remote destination, and native Z.
    for order in permutations(items):
        tag = "-".join(i.id for i in order)
        state = lua.table(status="active", count=0, cooking=lua.table(gathered=lua.table(), meals=0))
        s.story.quests[q.id] = state
        for index,item in enumerate(order):
            expected = next(i for i in items if not state.cooking.gathered[i.id])
            outside = capture(tag+"-from-harbor-"+str(index), q.hub)
            if check:
                assert (outside["action"], outside["target"]) == ("travel", expected.node), outside
                assert expected.name in outside["notice"]
            same = capture(tag+"-local-"+item.id, item.node, item)
            if check:
                assert same["action"] == "objective" and item.name in same["notice"] and "Z" in same["notice"], same
                assert same["nearby"] == "Z　"+item.name+"を採集する", same
                if item.id == "herb":
                    assert "二段目" in same["notice"], same
            collect()
            assert state.count == index+1 and state.cooking.gathered[item.id]
            after = capture(tag+"-collected-"+item.id, item.node, item)
            if check:
                remaining = next((i for i in items if not state.cooking.gathered[i.id]), None)
                destination = remaining.node if remaining else q.hub
                assert (after["action"], after["target"]) == ("travel", destination), after
        # The same completed basket must select the real stall before and after the market opens.
        for market in (False, True):
            unlock = q.cooking.marketStall
            s.story.quests[unlock.quest] = lua.table(status="complete", count=unlock.count) if market else None
            state.status, state.count, state.cooking.flavor = "active", 3, None
            stall = ctx.refs[63].stall(s, q)
            local = capture(tag+("-market" if market else "-old-stall"), q.hub, stall)
            assert ctx.C.frame(s).storyCooking.choosing
            if check:
                assert ("広場の屋台" if market else "西側の屋台") in local["notice"], local
            flavor = "herbal" if market else "spicy"
            ctx.C.action(s, "story_cook:"+q.id+":"+flavor)
            assert state.count == q.goal and state.cooking.flavor == flavor
            assert capture(tag+"-report-"+flavor, q.hub)["action"] == "report"
            buttons.Use.click()
            assert state.status == "complete"
            assert capture(tag+"-done-"+flavor, q.hub)["action"] == "done"
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("stage")
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    records = measure(args.directory, args.stage, args.check)
    args.output.write_text(json.dumps(records, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    print(f"{args.stage}: {len(records)} native Notice samples, 6 ingredient orders and both stall locations")
