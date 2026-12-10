"""Check Ronova's three lethal warnings and routes with ordinary movement input."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experience import LEVELS
from runtime import ROOT, runtime

lua, core = runtime()
encounter = json.loads((ROOT / "content/stygian-matches.json").read_bytes())["matches"]["ronova"]
manifest = json.loads((ROOT / "docs/stygian-motion-v1/MANIFEST.json").read_bytes())
move_specs = {move["id"]:move for move in manifest["entries"] if move["boss"] == "ronova"}
lane = encounter["arena"]
starts = (lane["left"]+8, 206, 370, 480, 595, 754, lane["right"]-8)


def advance(state, ticks=1, **input_keys):
    keys = lua.table_from(input_keys)
    for _ in range(ticks):
        core.step(state, 1/60, keys)


def fixed_card(card, start, side="player"):
    state = core.new(12)
    core.action(state, "story_start")
    core.grantExp(state, LEVELS[199]["maple_reference_total_exp_to_reach"], "quest")
    core.enterStoryNode(state, "snezhnaya-hub")
    core.action(state, "story_accept:stygian-ronova-commission")
    core.enterStoryNode(state, "sne-stygian-last-gate")
    core.action(state, "stygian_start:ronova:extreme:troupe")
    run = state.endgameRun
    assert run and run.rules.level and run.status == "fighting"
    if side == "companion":
        core.action(state, "swap")
        assert state.active == 2
    actor = state.actors[state.active]
    actor.x, actor.y, actor.vy, actor.ground = start, lane["floor"], 0, True
    run.phase, run.rest, run.protected = "ready", 0, 0
    run.stage = 4 if card == "RN08" else 2
    if run.stage == 2:
        run.index = next(i for i, name in run.orders[2].items() if name == card)
    advance(state)
    assert run.cast and run.cast.key == card and run.cast.t == 0
    return state, run.cast, actor


def authority_hits(state, cast):
    return [event.tick for event in state.events.values()
            if event.kind == "stygian:ronova:authority_lethal" and event.cast == cast.serial]


def walk_to(state, cast, actor, target, deadline):
    while abs(actor.x-target) > 13 and cast.t < deadline:
        advance(state, left=actor.x > target, right=actor.x < target)
    assert abs(actor.x-target) <= 13, (cast.key, cast.t, actor.x, target)


def view(state):
    return core.frame(state, "sprite", "h48c32").endgameRun


def escape_mark(start, side):
    state, cast, actor = fixed_card("RN05", start, side)
    earliest = view(state)
    assert "確定死" in earliest.hint and earliest.areas[1] and not earliest.areas[1].active
    advance(state, 84)
    lock = cast.mark
    assert "横へ" in view(state).hint
    advance(state, 18)
    # Wait a further 300 ms after the lock, then use ordinary horizontal input.
    goal = lock + (58 if lock < 480 else -58)
    walk_to(state, cast, actor, goal, 131)
    reached = cast.t
    advance(state, 138-cast.t)
    assert actor.hp > 0 and not authority_hits(state, cast)
    return dict(start=start, controlled=side, lockX=lock, endX=actor.x, safeAtTick=reached,
                timeSpareTicks=132-reached, warningAtTick=earliest.tick)


def collect_floor_pair(state, cast, actor, begins, deadline):
    advance(state, begins-cast.t)
    visible = view(state)
    assert visible.goal == 2 and len(visible.shadows)+visible.found == 3
    floor_shadows = sorted((item.x for item in visible.shadows.values() if item.y == lane["floor"]-24),
                           key=lambda x:abs(actor.x-x))
    remaining=2-visible.found
    assert len(floor_shadows)>=remaining
    for x in floor_shadows[:remaining]:
        walk_to(state, cast, actor, x, deadline-1)
    assert view(state).found >= 2
    return cast.t


def collect_return(start, side):
    state, cast, actor = fixed_card("RN06", start, side)
    first = view(state)
    assert first.tick == 0 and "影を二つ" in first.hint
    taken = collect_floor_pair(state, cast, actor, 60, 660)
    advance(state, 132)
    assert actor.hp>0 and not authority_hits(state, cast)
    return dict(start=start, controlled=side, objectiveAtTick=first.tick, collectedAtTick=taken,
                timeSpareTicks=660-taken)


def reach_final_gate(start, side):
    state, cast, actor = fixed_card("RN08", start, side)
    first = view(state)
    assert first.tick == 0 and "終告" in first.hint
    taken = collect_floor_pair(state, cast, actor, 252, 612)
    advance(state, 612-cast.t)
    opened = view(state)
    gate = opened.gate
    assert gate and "門の中へ" in opened.hint
    walk_to(state, cast, actor, gate.x, 839)
    reached = cast.t
    advance(state, 841-cast.t)
    assert actor.hp>0 and view(state).finalVerdict=="gate" and not authority_hits(state, cast)
    return dict(start=start, controlled=side, collectedAtTick=taken, gateX=gate.x,
                gateAtTick=opened.tick, insideAtTick=reached, timeSpareTicks=840-reached)


def check_miss(card, expected):
    state, cast, _ = fixed_card(card, 480)
    advance(state, expected)
    assert authority_hits(state, cast)==[expected]
    return expected


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT/"evidence/ronova-verdict-movement.json")
    options = parser.parse_args()
    checks = {}
    for key, runner, first in (("RN05", escape_mark,132),("RN06",collect_return,708),("RN08",reach_final_gate,840)):
        windows = [row for row in move_specs[key]["active_windows"] if row[2] == "authority_lethal"]
        assert windows[0][0] == first
        checks[key] = dict(firstLethalTick=first, stationaryFailureTick=check_miss(key,first),
                           routes=[runner(start,side) for side in ("player","companion") for start in starts])
    proof = dict(mode="extreme", tickRate=60, fixedStart="Select each original card before tick zero with the normal match scheduler.",
                 movement="Standard left/right input after tick zero; no dodge or position override during the card.",
                 checks=checks)
    options.output.write_text(json.dumps(proof,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print("Ronova extreme: 42 routes using regular movement and three stationary lethal controls passed.")


if __name__ == "__main__":
    main()
