"""Check each benchmark loadout against ordinary field spawns and the game's loot function."""
import argparse
from pathlib import Path

from measure_web_boss_combat import GEAR, LEVELS, dump, gear_route_planner, reachable_artifact, roster


def main(output):
    lua, core, _, _ = gear_route_planner()
    sample = lua.eval("""function(C, s, enemy, level, rarity, targets)
        local hits = {}
        for roll = 1, 50000 do
            C.dropHuntArtifact(s, enemy)
            local drop = table.remove(s.inventory.ground).item
            if drop.itemLv == level and drop.rarity == rarity then
                for index = drop.slot, #targets, 5 do
                    local want = targets[index]
                    if not hits[index] and drop.setId == want.setId and drop.subpair == want.subpair then
                        hits[index] = roll
                        break
                    end
                end
            end
            local complete = true
            for index = 1, #targets do if not hits[index] then complete = false; break end end
            if complete then return hits end
        end
        error('The expected five-slot loadout was not observed')
    end""")
    checks = []
    for case in roster():
        for gear in GEAR:
            level = case["level"]
            ilvl, rarity, source = reachable_artifact(level, gear)
            old_ilvl, old_rarity, old = reachable_artifact(level, gear, True)
            state = core.new(12)
            core.action(state, "story_start")
            core.grantExp(state, LEVELS[level-1]["maple_reference_total_exp_to_reach"], "quest")
            assert state.progression.level == level
            for owner in (1, 2):
                state.active = owner
                for slot in range(1, 6):
                    item_id = state.inventory.nextId
                    assert core.giveArtifact(state, slot, ilvl, rarity)
                    core.action(state, f"artifact_equip:{item_id}")
            state.active = 1
            core.enterStoryNode(state, source["node"])
            assert state.story.node == source["node"]
            enemy = next(e for e in state.enemies.values() if e.spawnId == source["enemyId"])
            assert enemy.level == source["sourceLevel"] <= level and not enemy.boss and not enemy.dailyElite
            assert enemy.expRole == "normal" or (enemy.expRole is None and not enemy.storyName)
            assert source["gateRoute"][-1] == state.story.node
            rolls = sample(core, state, enemy, ilvl, rarity, state.inventory["items"])
            checks.append({"boss":case["bossId"], "level":level, "gear":gear,
                           "legacy":{"sourceLevel":old["sourceLevel"], "itemLevel":old_ilvl, "rarity":old_rarity},
                           "source":source, "itemLevel":ilvl, "rarity":rarity,
                           "firstMatchingDropBySlot":{"traveler":[rolls[slot] for slot in range(1,6)],
                                                      "amber":[rolls[slot] for slot in range(6,11)]}})
    assert len(checks) == 69
    output.parent.mkdir(parents=True, exist_ok=True)
    dump(output, {"scope":"Gate eligibility uses the Lua atlas planner from Mondstadt, with a healthy traveler at the encounter level. Each selected spawn and both actors' five equipped artifact profiles were independently checked in Lua. Drop trials start after the on-kill drop chance succeeds; two actors need two separate drops.",
                  "rows":checks})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
