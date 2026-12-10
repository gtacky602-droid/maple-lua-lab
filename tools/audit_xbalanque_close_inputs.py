"""Replay four extreme Xbalanque attacks after their first visible area or ray."""

import json
from audit_boss_reaction_routes import C, ROOT, LEVELS, step
from audit_moon_captain_inputs import CONDITIONS


def run(key, route, reaction, delay, offset, mode="extreme", prepare=None):
    s = C.new(12)
    C.action(s, "story_start")
    C.grantExp(
        s,
        LEVELS[187 if mode == "extreme" else 111]["maple_reference_total_exp_to_reach"],
        "quest",
    )
    C.enterStoryNode(s, "natlan-hub")
    C.action(s, "story_accept:stygian-xbalanque-commission")
    C.enterStoryNode(s, "natlan-solar-court")
    C.action(s, "stygian_start:xbalanque:" + mode + ":troupe")
    w = s.endgameRun
    a = s.actors[1]
    s.actors[2].hp = 0
    for i in w.spec.moves.keys():
        w.solo[i] = True
    w.stage = 1 if key in list(w.spec.p1Order.values()) else 2
    order = w.spec.p1Order if w.stage == 1 else w.rules.p2Order
    w.index = list(order.values()).index(key) + 1
    a.x, a.y, a.inv, a.ground = w.boss.x + offset, 480, 0, True
    restore = prepare(w) if prepare else None
    while not w.cast:
        step(s)
    c = w.cast
    if restore:
        restore()
    assert c.key == key
    start = a.hp
    cue = arrived = dodge_at = None
    hits = []
    first = c.data.windows[1][1]
    for t in range(c.data.total):
        if not w.cast or w.cast.key != key:
            break
        if cue is None:
            view = C.frame(s, "rect", "standard").endgameRun
            if len(view.areas) > 0 or (view.rays and len(view.rays) > 0):
                cue = t
                warning = [
                    view.hint,
                    len(view.areas),
                    len(view.rays) if view.rays else 0,
                ]
        act = route != "idle" and cue is not None and t >= cue + reaction + delay
        if act and arrived is None:
            arrived = t
        if act and route == "cross-dodge" and t == max(arrived, first - 6):
            C.action(s, "dodge")
            dodge_at = t
        direction = -1 if offset > 0 else 1
        if route == "retreat":
            direction = -direction
        hp = a.hp
        step(s, left=act and direction < 0, right=act and direction > 0)
        if a.hp < hp:
            hits.append([t + 1, hp - a.hp, round(a.x, 2)])
    assert cue is not None and cue < first, (key, cue)
    return dict(
        move=key,
        mode=mode,
        offset=offset,
        reaction=reaction,
        delay=delay,
        route=route,
        firstVisible=cue,
        firstActive=first,
        warning=warning,
        firstInput=arrived,
        dodgeAt=dodge_at,
        hpBefore=start,
        hpAfter=a.hp,
        hits=hits,
    )


if __name__ == "__main__":
    rows = []
    for key in ("XB01", "XB02", "XB03", "XB04"):
        for offset in [-80, 80]:
            control = run(key, "idle", 0, 0, offset)
            assert control["hits"]
            print(key, offset, control["hits"], flush=True)
            rows.append(control)
            for route in ("retreat", "cross", "cross-dodge"):
                group = [run(key, route, r, d, offset) for r, d in CONDITIONS]
                print(route, sum(not f["hits"] for f in group), flush=True)
                for v in group:
                    if v["hits"]:
                        assert v == run(key, route, v["reaction"], v["delay"], offset)
                rows.extend(group)
    (ROOT / "evidence/boss-geometry/xbalanque-close-inputs.json").write_text(
        "[\n"
        + ",\n".join(
            json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows
        )
        + "\n]\n",
        encoding="utf8",
    )
