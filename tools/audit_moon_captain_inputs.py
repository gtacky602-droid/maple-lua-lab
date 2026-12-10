"""Delay normal directional input from the first visible hazard of each fixed cast."""

import json
from audit_boss_reaction_routes import C, LEVELS, ROOT, step

MOON = ("WM02", "WM03", "WM04", "WM05", "WM06", "WM07")
CAPTAIN = ("CP01", "CP02", "CP05")
CONDITIONS = [(r, d) for r in (15, 24) for d in (0, 15, 30)]


def setup(key, offset=None, prepare=None):
    moon = key in MOON
    s = C.new(12)
    C.action(s, "story_start")
    C.grantExp(
        s, LEVELS[131 if moon else 194]["maple_reference_total_exp_to_reach"], "quest"
    )
    if moon:
        C.enterStoryNode(s, "nod-town")
        C.enterStoryNode(s, "nod-false-moon-court")
        w, spec = C.currentWeeklyBoss(s)
        w.cast, w.rest = None, 0
        w.index = list(spec.order.values()).index(key) + 1
        source_x = w.primary.x
    else:
        C.enterStoryNode(s, "snezhnaya-hub")
        C.action(s, "story_accept:stygian-capitano-commission")
        C.enterStoryNode(s, "sne-stygian-frost-court")
        C.action(s, "stygian_start:capitano:extreme:troupe")
        w = s.endgameRun
        p1 = list(w.spec.p1Order.values())
        w.stage = 1 if key in p1 else 2
        w.index = (p1 if w.stage == 1 else list(w.rules.p2Order.values())).index(
            key
        ) + 1
        source_x = w.boss.x
    a = s.actors[1]
    a.x, a.y, a.ground, a.vy, a.inv = (
        source_x + (offset if offset is not None else (-150 if key == "WM02" else -80)),
        480,
        True,
        0,
        0,
    )
    s.actors[2].hp = 0
    if prepare is not None:
        prepare(w)
    for _ in range(600):
        if w.cast:
            break
        step(s)
    assert w.cast and w.cast.key == key
    return s, w, a


def cue_boxes(s, moon):
    frame = C.frame(s, "rect", "standard")
    if moon:
        return [
            [v.lo, v.hi, v.y - v.h, v.y]
            for v in frame.weeklyBoss.falseMoon.warnings.values()
        ]
    return [
        [v.left, v.right, v.top, v.bottom]
        for v in frame.endgameRun.areas.values()
        if not v.active
    ]


def run(key, route, reaction, delay, expected_cue=None):
    s, w, a = setup(key)
    moon = key in MOON
    c = w.cast
    idle = route == "idle"
    hp = a.hp
    start = [a.x, a.y]
    cue = first_input = None
    boxes = []
    hits = []
    positions = []
    dodge_tick = None
    windows = [
        list(v.values()) for v in (c.move.windows if moon else c.data.windows).values()
    ]
    for _ in range(1600):
        if not w.cast or w.cast.key != key:
            break
        t = c.t
        if cue is None and (expected_cue is None or t == expected_cue):
            boxes = cue_boxes(s, moon)
            if boxes:
                cue = t
        moving = not idle and cue is not None and t >= cue + reaction + delay
        if moving and first_input is None:
            first_input = t
        if (
            moving
            and route == "right-dodge"
            and t == max(first_input, windows[0][0] - 6)
        ):
            C.action(s, "dodge")
            dodge_tick = t
        if t in (cue, first_input, windows[0][0] - 1, windows[0][0]):
            positions.append([t, round(a.x, 2), round(a.y, 2), a.hp])
        old = a.hp
        step(
            s,
            left=moving and route == "left",
            right=moving and route in ("right", "right-dodge"),
        )
        if a.hp < old:
            hits.append(
                dict(tick=t + 1, damage=old - a.hp, x=round(a.x, 2), y=round(a.y, 2))
            )
    else:
        raise AssertionError(("cast did not end", key))
    assert cue is not None and cue < windows[0][0]
    return dict(
        move=key,
        mode="weekly" if moon else "extreme",
        route=route,
        start=start,
        reaction=reaction,
        inputDelay=delay,
        firstVisible=cue,
        firstBoxes=boxes,
        deliveredAt=first_input,
        firstActive=windows[0][0],
        windows=windows,
        positions=positions,
        dodgeAt=dodge_tick,
        observedThrough=c.t,
        hpBefore=hp,
        hpAfter=a.hp,
        hits=hits,
        end=[round(a.x, 2), round(a.y, 2)],
    )


if __name__ == "__main__":
    rows = []
    for key in MOON + CAPTAIN:
        control = run(key, "idle", 0, 0)
        assert control["hits"], ("idle control must take damage", key)
        cue = control["firstVisible"]
        rows.append(control)
        print(key, control["start"], cue, control["hits"], flush=True)
        for route in (
            ["left", "right", "right-dodge"] if key in CAPTAIN else ["left", "right"]
        ):
            group = [run(key, route, r, d, cue) for r, d in CONDITIONS]
            for trace in group:
                assert (
                    trace["deliveredAt"]
                    == cue + trace["reaction"] + trace["inputDelay"]
                )
                if trace["hits"]:
                    repeat = run(
                        key, route, trace["reaction"], trace["inputDelay"], cue
                    )
                    assert repeat == trace
                    trace["failureReproduced"] = True
            print(route, sum(not row["hits"] for row in group), flush=True)
            rows.extend(group)
    (ROOT / "evidence/boss-geometry/moon-captain-inputs.json").write_text(
        "[\n"
        + ",\n".join(
            json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in rows
        )
        + "\n]\n",
        encoding="utf8",
    )
