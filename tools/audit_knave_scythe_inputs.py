"""Compare ordinary escape directions for the Knave's single and double scythes."""

import json
from audit_boss_reaction_routes import C, LEVELS, ROOT, step
from audit_moon_captain_inputs import CONDITIONS

KEYS = ("WK01", "WK02", "WK05", "WK06", "WK10", "WK14", "WK15", "WK18")


def run(key, r, d, route, glyph="circle", offset=None):
    s = C.new(12)
    C.action(s, "story_start")
    C.grantExp(s, LEVELS[87]["maple_reference_total_exp_to_reach"], "quest")
    C.enterStoryNode(s, "fontaine-hub")
    C.enterStoryNode(s, "knave-crimson-court")
    w, spec = C.currentWeeklyBoss(s)
    w.form = 1 if key in list(spec.first.values()) else 2
    if w.form == 2:
        w.primary.hp = spec.secondHp
    order = spec.first if w.form == 1 else spec.second
    w.index = list(order.values()).index(key) + 1
    w.cast, w.rest, w.lastDeclaration, w.glyph = None, 0, w.clock, glyph
    s.actors[2].hp = 0
    a = s.actors[1]
    a.x = (
        spec.center
        if key in ("WK10", "WK14")
        else w.primary.x
        + (offset if offset is not None else {"WK02": -128, "WK06": -60}.get(key, -80))
    )
    a.y, a.vy, a.ground, a.inv = 480, 0, True, 0
    while not w.cast:
        step(s)
    c = w.cast
    assert c.key == key and c.t == 0
    view = C.frame(s, "rect", "standard").weeklyBoss.knave
    areas = [[z.lo, z.hi, z.at] for z in view.warnings.values()]
    assert areas and min(z[2] for z in areas) > 0
    before = a.hp
    start = a.x
    hits = []
    actions = []
    final_tick = 0
    for t in range(c.move.total):
        if not w.cast or w.cast.key != key:
            break
        moving = route != "idle" and t >= r + d
        goal = 900 if route in ("right", "right-dodge") else 60
        if route == "shift":
            # The second side-lane warning is already present at t0.
            # Cross to the boundary between central and outer lanes after the first swing.
            goal = 320 if t < c.move.windows[2][1] else 186
        if moving and (not actions or goal != actions[-1][1]):
            actions.append([t, goal])
        if (
            moving
            and route == "right-dodge"
            and t == max(r + d, c.move.windows[1][1] - 6)
        ):
            C.action(s, "dodge")
        hp = a.hp
        step(s, right=moving and a.x < goal - 2, left=moving and a.x > goal + 2)
        final_tick = t + 1
        if a.hp < hp:
            contact = any(
                ev.kind == "knave:" + key + ":hit" and ev.t == s.t
                for ev in s.events.values()
            )
            hits.append(
                [
                    final_tick,
                    hp - a.hp,
                    round(a.x, 2),
                    round(a.y, 2),
                    "hit"
                    if contact
                    else "debt-drain"
                    if w.actors[a].debt > 0
                    and w.actors[a].nextDrain == w.debtClock + spec.debt.drainEvery
                    else "other",
                ]
            )
    return dict(
        move=key,
        form=w.form,
        glyph=c.variant,
        startX=start,
        route=route,
        reaction=r,
        inputDelay=d,
        firstCue=0,
        dodgeAt=max(r + d, c.move.windows[1][1] - 6)
        if route == "right-dodge"
        else None,
        firstAreas=areas,
        delivered=actions,
        through=final_tick,
        hpBefore=before,
        hpAfter=a.hp,
        hits=hits,
    )


if __name__ == "__main__":
    rows = []
    for k in KEYS:
        for g in ["circle", "cross"] if k == "WK10" else ["circle"]:
            idle = run(k, 0, 0, "idle", g)
            print(k, g, idle["startX"], idle["hits"], flush=True)
            assert any(hit[-1] == "hit" for hit in idle["hits"])
            rows.append(idle)
            for route in (
                ["left", "right", "shift"]
                if k in ("WK10", "WK14")
                else ["left", "right", "right-dodge"]
                if k == "WK01"
                else ["left", "right"]
            ):
                group = [run(k, r, d, route, g) for r, d in CONDITIONS]
                for v in group:
                    if v["hits"]:
                        assert run(k, v["reaction"], v["inputDelay"], route, g) == v
                print(route, sum(not v["hits"] for v in group), flush=True)
                rows.extend(group)
    out = ROOT / "evidence/boss-geometry/knave-scythe-inputs.json"
    out.write_text(
        "[\n"
        + ",\n".join(
            json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in rows
        )
        + "\n]\n",
        encoding="utf8",
    )
