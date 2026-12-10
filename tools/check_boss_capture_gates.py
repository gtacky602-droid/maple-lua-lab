"""Exercise the shipped portal, commission and desk actions from the real entrance side."""

from pathlib import Path
from argparse import ArgumentParser
import hashlib, json
from audit_capitano_close_timing import packed_runtime


def probe(core, vm, seed, row, cap):
    s = core.restore(vm.table_from(seed, recursive=True), 12)
    core.setContentLevelCap(s, 80 if cap else 200)
    while not cap and s.progression.level < row["level"]:
        core.grantExp(
            s, core.expNeeded(s.progression.level) - s.progression.xp, "quest"
        )
    # Dedicated fixture places the earned save at the entrance. Reaching it
    # from the start of the beta is a distinct acceptance test.
    core.enterStoryNode(s, row["hub"])
    if row["quest"]:
        core.action(s, "story_accept:" + row["quest"])
    core.enterStoryNode(s, row["origin"])
    a = s.actors[s.active]
    a.x, a.y, a.vy, a.ground = row["gateX"], row["gateY"], 0, True
    f = core.frame(s, "rect", "standard")
    portal = f.storyNearbyPortal
    resp = dict(
        source=s.story.node,
        portal=portal.to if portal else None,
        level=s.progression.level,
        requestedLevel=row["level"],
    )
    if row["kind"] == "weekly":
        desk = f.weeklyDesk
        resp["desk"] = desk.id if desk else None
        modes = list(desk.modes.values()) if desk else []
        entry = next((m for m in modes if m.id == "entry"), None)
        resp["entryModeLevel"] = entry.level if entry else None
        resp["menuAvailable"] = bool(entry.available) if entry else False
        normal = core.restore(core.checkpoint(s), 12)
        core.enterStoryNode(normal, row["origin"])
        na = normal.actors[normal.active]
        na.x, na.y, na.ground = row["gateX"], row["gateY"], True
        core.action(normal, "story_portal:" + row["node"])
        normal_slot, normal_spec = core.currentWeeklyBoss(normal)
        resp["storyPortalStarted"] = bool(normal_slot and normal_spec.id == row["id"])
        resp["storyPortalNode"] = normal.story.node
        resp["storyPortalNotice"] = normal.storyNotice
        core.action(
            s,
            "weekly_start:" + row["id"] + ":entry"
            if entry
            else "story_portal:" + row["node"],
        )
        slot, spec = core.currentWeeklyBoss(s)
        resp["started"] = bool(slot and spec.id == row["id"])
    else:
        core.action(s, "story_portal:" + row["node"])
        f = core.frame(s, "rect", "standard")
        desk = f.stygianDesk
        resp["desk"] = desk.id if desk else None
        modes = {m.id: m for m in desk.modes.values()} if desk else {}
        resp["menuAvailable"] = bool(
            modes.get("extreme") and modes["extreme"].available
        )
        resp["entryModeLevel"] = modes["extreme"].level if "extreme" in modes else None
        core.action(s, "stygian_start:" + row["id"] + ":extreme:troupe")
        resp["started"] = bool(s.endgameRun and s.endgameRun.match == row["id"])
    resp["resultNode"] = s.story.node
    resp["notice"] = s.storyNotice
    return resp


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("gil", type=Path)
    p.add_argument("registry", type=Path)
    p.add_argument("journey", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    ctx, vm = packed_runtime(a.gil, a.gil.parent, a.gil.stem)
    registry = json.loads(a.registry.read_bytes())

    def seed(lv):
        source = registry["earnedSeeds"][str(lv)]
        path = a.journey / source["path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == source["sha256"]
        return json.loads(path.read_bytes())

    results = {
        r["id"]: {
            "recommended": probe(ctx.C, vm, seed(r["seed"]), r, False),
            "level80": probe(ctx.C, vm, seed(80), r, True),
        }
        for r in registry["cases"]
    }
    a.out.write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(
        [
            (
                r["controller"],
                results[r["id"]]["recommended"]["started"],
                results[r["id"]]["level80"]["started"],
            )
            for r in registry["cases"]
        ]
    )
