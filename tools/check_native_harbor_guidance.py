"""Capture the central Notice and nearby action directly from a packed stage."""
import argparse
import json
from pathlib import Path

from check_native_cave_guidance import open_stage

HARBOR = "liyue-harbor"
YARD = "liyue-loading-yard"
QUARRY = "liyue-quarry-post"
RIVER = "liyue-river-trail"
PLANKS = "liyue-cliff-planks"


def measure(directory, stage):
    ctx, lua = open_stage(directory, stage)
    get = lua.eval("""function(fn,key)
      for i=1,255 do local k,v=debug.getupvalue(fn,i); if k==key then return v end; if not k then break end end
      error('missing upvalue '..key)
    end""")
    redraw = get(ctx.update, "redraw")
    quest_text = get(redraw, "questText")
    step = get(quest_text, "questStep")
    buttons = lua.globals().buttons
    lua.execute("archiveHooks.Maple_ArchiveLoaded('',{0,0})")
    ctx.update(3.2)
    s = ctx.state()[0]
    ctx.C.action(s, "story_start")
    buttons.Quests.click()
    samples = {}
    def select(qid):
        q = next(q for q in ctx.refs[78].quests.values() if q.id == qid)
        for _ in range(len(ctx.refs[78].quests)):
            redraw()
            if ctx.hud.questName == q.name:
                return q
            buttons.Next.click()
        raise AssertionError(qid)

    def sample(label, node, item=None):
        ctx.C.enterStoryNode(s, node)
        if item:
            actor = s.actors[s.active]
            actor.x, actor.y = item.x, item.y
        redraw()
        ctx.hud.arrivalUntil = 0
        redraw()
        notice = ctx.owner.object.GetChild(ctx.owner.object, "Notice").text
        assert notice == quest_text()
        action = step()
        samples[label] = {"notice": notice, "nearby": ctx.hud.routeText, "action":action[0],
                          "target":action[1] if action[0]=="travel" else None}

    q = select("liyue-market-delivery")
    cargo = lua.table(delivered=lua.table(), guardCleared=False, recovered=False)
    state = lua.table(status="active", count=0, delivery=cargo)
    s.story.quests[q.id] = state
    pot, vessel, wheel = q.delivery.packages.values()
    sample("delivery accepted", HARBOR, pot)
    cargo.delivered.pot = True
    state.count = 1
    sample("pot delivered", HARBOR, vessel)
    cargo.delivered.vessel = True
    state.count = 2
    sample("only wheel missing", HARBOR)
    sample("yard guard", YARD)
    cargo.guardCleared = True
    sample("wheel on platform", YARD, q.delivery.cache)
    events = lua.globals().events
    def z():
        events.KeyboardCraftspersonKey12Down()
        events.KeyboardCraftspersonKey12Up()
    z()
    assert cargo.recovered and state.count == 2
    sample("wheel picked up", YARD)
    sample("return to repair shop", HARBOR, wheel)
    cargo.delivered.wheel = True
    state.count = 3
    sample("delivery report", HARBOR)
    # A player can take the wheel before delivering the other parcels.
    state.count = 0
    cargo.delivered = lua.table()
    sample("all three carried", HARBOR, wheel)
    cargo.delivered.wheel = True
    state.count = 1
    sample("wheel delivered first", HARBOR, pot)
    state.status = "complete"
    q = select("liyue-caravan-search")
    state = lua.table(status="active", count=0, inspected=lua.table())
    s.story.quests[q.id] = state
    sample("caravan accepted", HARBOR)
    for clue in q.trail.clues.values():
        state.count, state.inspected = 0, lua.table()
        sample("find " + clue.id, clue.node, clue)
        z()
        assert state.count == 1 and state.inspected[clue.id]
        sample("found " + clue.id, clue.node)
        sample("harbor after " + clue.id, HARBOR)
    sample("meet caravan", QUARRY, q.trail.meeting)
    z()
    assert state.count == 2 and state.inspected.caravan
    sample("guard remains", QUARRY)
    state.count = 3
    sample("return by lift", QUARRY)
    sample("caravan report", HARBOR)
    buttons.Use.click()
    assert state.status == "complete"
    sample("caravan complete", HARBOR)
    return samples


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage_dir", type=Path)
    p.add_argument("stage")
    p.add_argument("out", type=Path)
    a = p.parse_args()
    records = measure(a.stage_dir, a.stage)
    a.out.write_text(json.dumps(records, ensure_ascii=False, indent=2)+"\n",encoding="utf8")
    print(len(records), a.stage)

