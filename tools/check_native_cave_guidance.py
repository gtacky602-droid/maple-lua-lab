"""Replay the cave's central Notice and nearby Z prompt in a packed native view."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUEST = "mond-bennett-cave"
UPPER = "mond-bennett-ledge"
DEPTH = "mond-bennett-depth"
TOWN = "mond-town"
ROAD = "mond-road"


def open_stage(directory, stage):
    # Bootstrap the standard packed UI harness (57 GIL/readback matches, fresh mock UI).
    loader = directory / "regressions.py"
    source = loader.read_text(encoding="utf8")
    marker = "if kind == 'fresh':"
    assert source.count(marker) == 1
    scope = {"__file__": str(loader)}
    saved = sys.argv
    try:
        sys.argv = [str(loader), stage, str(ROOT), "cave"]
        exec(compile(source.split(marker)[0], str(loader), "exec"), scope)
    finally:
        sys.argv = saved
    return scope["ctx"], scope["lua"]


def measure(directory, stage):
    ctx, lua = open_stage(directory, stage)
    # Read the original closures to inspect the displayed action, force a redraw without
    # stepping the physics clock, and capture the mock UI control written by native Lua.
    get = lua.eval("""function(fn,key)
      for i=1,255 do local k,v=debug.getupvalue(fn,i);if k==key then return v end;if not k then break end end
      error('missing upvalue '..key)
    end""")
    redraw = get(ctx.update, "redraw")
    quest_text = get(redraw, "questText")
    quest_step = get(quest_text, "questStep")
    buttons = lua.globals().buttons
    lua.execute("archiveHooks.Maple_ArchiveLoaded('',{0,0})")
    ctx.update(3.2)  # Expire the fresh-save notification before reading the central Notice.
    ctx.C.action(ctx.state()[0], "story_start")
    buttons.Quests.click()
    for _ in range(len(ctx.refs[78].quests)):
        redraw()
        if ctx.hud.questName == '大当たりは、帰り道':
            break
        buttons.Next.click()
    specs = list(ctx.refs[78].quests.values())
    q = next(q for q in specs if q.id == QUEST)
    s = ctx.state()[0]
    cases = []
    def sample(label, node, status, count, *, falling=False, near=None):
        ctx.C.enterStoryNode(s, node)
        s.story.quests[QUEST] = lua.table(status=status, count=count) if status else None
        s.caveFall = lua.table(elapsed=.12, y=315) if falling else None
        s.caveNotice = "前の調査の一時メッセージ"
        if near:
            a = s.actors[s.active]
            a.x, a.y = near.x, near.y
        # The 2.2 s arrival title must expire before checking the interaction label.
        redraw()
        ctx.hud.arrivalUntil = 0
        redraw()
        values = quest_step()
        action, value = values[:2]
        t = ctx.owner.object.GetChild(ctx.owner.object, "Notice").text
        assert t == quest_text() and ctx.hud.questName == q.name, (label, t, quest_text(), ctx.hud.questName, q.name, ctx.state()[2:])
        cases.append(dict(case=label, node=node, status=status, count=count, action=action,
                          destination=value if action=="travel" else None,
                          caption=t, nearby=ctx.hud.routeText if near else None))
        return cases[-1]

    sample("unaccepted elsewhere", ROAD, None, 0)
    sample("accept at hub", TOWN, None, 0)
    for count, site in enumerate([q.cave.guide, q.cave.chest, None, q.cave.ore]):
        sample(f"elsewhere {count}", ROAD, "active", count)
        sample(f"at site {count}", DEPTH if count==3 else UPPER, "active", count, near=site)
    sample("falling", UPPER, "active", 3, falling=True)
    sample("upper after reopening shaft", UPPER, "active", 3)
    sample("ore collected", DEPTH, "active", 4)
    sample("report at hub", TOWN, "active", 4)
    sample("reported at hub", TOWN, "complete", 4)
    sample("reported in mine", DEPTH, "complete", 4)
    prior = sample("before denied warp", ROAD, "active", 3)
    buttons.Use.click()
    redraw()
    denied = quest_text()
    assert s.story.node == ROAD and denied != prior["caption"] and "地図" in denied
    prior["deniedWarpCaption"] = denied
    landing = sample("mine after denied warp", DEPTH, "active", 3, near=q.cave.ore)
    events = lua.globals().events
    ore_before = s.inventory.upgradeOre
    for _ in range(2):
        events.KeyboardCraftspersonKey12Down()
        events.KeyboardCraftspersonKey12Up()
    assert s.story.quests[QUEST].count == 4 and s.inventory.upgradeOre == ore_before + 1
    ctx.C.enterStoryNode(s, TOWN)
    xp, mora = s.progression.questXp, s.mora
    buttons.Use.click()
    buttons.Use.click()
    reward = [s.progression.questXp - xp, s.mora - mora]
    assert s.story.quests[QUEST].status == "complete" and reward == [q.xp, q.mora]
    landing["twoZPressesOreGain"] = s.inventory.upgradeOre - ore_before
    landing["twoReportPressesReward"] = dict(xp=reward[0], mora=reward[1])
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("stage")
    parser.add_argument("out", type=Path)
    parser.add_argument("--baseline-stage", default="MAPLE_R467")
    args = parser.parse_args()
    original = measure(args.base, args.baseline_stage)
    candidate = measure(args.candidate, args.stage)
    before = {r["case"]: r for r in original}
    after = {r["case"]: r for r in candidate}
    assert before["at site 3"]["destination"] == UPPER
    assert after["falling"]["action"] == "objective" and "落下中" in after["falling"]["caption"]
    for count, expected in enumerate(["洞窟の話", "宝箱を開け", "引き返そう", "光る鉱石"]):
        site = after[f"at site {count}"]
        assert expected in site["caption"] and site["action"] == "objective", site
        assert after[f"elsewhere {count}"]["destination"] == (DEPTH if count == 3 else UPPER)
    assert after["at site 3"]["nearby"] == "Z　光る鉱石を拾う"
    assert after["mine after denied warp"]["caption"] == after["at site 3"]["caption"]
    assert before["mine after denied warp"]["caption"] == before["before denied warp"]["deniedWarpCaption"]
    assert after["at site 0"]["nearby"] == "Z　ベネットに洞窟の道を聞く"
    assert after["at site 1"]["nearby"] == "Z　宝箱を開ける"
    assert after["upper after reopening shaft"]["destination"] == DEPTH
    assert after["ore collected"]["destination"] == TOWN and "ベネットに報告" in after["ore collected"]["caption"]
    for key in ["unaccepted elsewhere", "accept at hub", "report at hub", "reported at hub", "reported in mine"]:
        assert before[key] == after[key], key
    assert after["unaccepted elsewhere"]["destination"] == TOWN
    assert after["accept at hub"]["action"] == "accept" and after["report at hub"]["action"] == "report"
    assert after["reported in mine"]["action"] == after["reported at hub"]["action"] == "done"
    args.out.write_text(json.dumps({"baseline":original,"candidate":candidate}, ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(f"{len(candidate)} native UI states passed")


if __name__ == "__main__":
    main()
