"""Explore Xbalanque telegraphs without modifying regular game data."""

import json
from audit_boss_reaction_routes import L, ROOT, C, LEVELS, step
from audit_xbalanque_close_inputs import run, CONDITIONS
from contextlib import ExitStack

STARTS = (-80, 80, -40, 40, -20, 20)
ORIGINAL = {"XB01": 36, "XB02": 42, "XB03": 48}


def adjusted(w, key, shift):
    old = w.spec.moves[key]
    shift = ORIGINAL[key] + shift - old.windows[1][1]
    card = L.table_from(dict(old.items()))
    card.windows = L.table_from(
        [[p[1] + shift, p[2] + shift] for p in old.windows.values()], recursive=True
    )
    card.total, card.recovery = old.total + shift, old.recovery + shift
    if old.raiseTell:
        card.raiseTell = old.raiseTell + shift
    w.spec.moves[key] = card
    return lambda: w.spec.moves.__setitem__(key, old)


def trial(key, t, offset, r, d, mode, route):
    return run(
        key, route, r, d, offset, mode, lambda w: adjusted(w, key, t - ORIGINAL[key])
    )


SELECTED = {"XB01": 76, "XB02": 76, "XB03": 75}


def chain(variant, version, mode, offset, r, d, idle, route="far"):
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
    s.actors[2].hp = 0
    a = s.actors[1]
    w.stage, w.rest, w.ordinary = 3, 0, 0
    for k in w.spec.moves.keys():
        w.solo[k] = True
    w.index = list(w.rules.p3Order.values()).index("XB07:" + variant) + 1
    a.x, a.y, a.ground, a.inv = w.boss.x + offset, 480, True, 0
    with ExitStack() as stack:
        if version in ("baseline", "shared"):
            target = SELECTED if version == "shared" else ORIGINAL
            for k, first in target.items():
                stack.callback(adjusted(w, k, first - ORIGINAL[k]))
            patterns = w.spec.moves["XB07"].variants
            original = patterns[variant]
            kids = list(original.children.values())
            one, two = [v.key for v in kids]
            delays = [target.get(k, 0) - ORIGINAL.get(k, 0) for k in (one, two)]
            pattern = L.table_from(dict(original.items()))
            old_total, old_recovery, old_at = {
                "A": (318, 210, 108),
                "B": (456, 348, 156),
                "C": (420, 312, 180),
            }[variant]
            pattern.total = old_total + sum(delays)
            pattern.recovery = old_recovery + sum(delays)
            pattern.children = L.table_from(
                [{"key": one, "at": 0}, {"key": two, "at": old_at + delays[0]}],
                recursive=True,
            )
            patterns[variant] = pattern
            stack.callback(patterns.__setitem__, variant, original)
        while not w.cast:
            step(s)
        c = w.cast
        assert c.variant == variant
        children = []
        hits = []
        go = None
        seen = 0
        for t in range(c.total):
            child = c.child
            if c.childIndex != seen:
                f = C.frame(s, "rect", "standard").endgameRun
                if (
                    len(f.areas) > 0
                    or f.road
                    or f.landing
                    or (f.rays and len(f.rays) > 0)
                ):
                    seen = c.childIndex
                    children.append(
                        dict(
                            move=child.key,
                            cue=t,
                            offset=child.offset,
                            firstImpact=t + child.data.windows[1][1] - child.t,
                        )
                    )
                    due = t + r + d
                    goal = 52 if a.x > w.boss.x else 908
                    if route == "near":
                        goal = w.boss.x + (-48 if a.x > w.boss.x else 48)
            if not idle and children and t == due:
                go = goal
            hp = a.hp
            step(
                s,
                left=go is not None and a.x > go + 2,
                right=go is not None and a.x < go - 2,
            )
            if a.hp < hp:
                hits.append([t + 1, child.key, hp - a.hp])
        assert len(children) == 2 and children[1]["offset"] == c.pattern.children[2].at
        return dict(
            variant=variant,
            total=c.total,
            version=version,
            mode=mode,
            offset=offset,
            reaction=r,
            delay=d,
            idle=idle,
            route=route,
            children=children,
            hits=hits,
            hp=a.hp,
        )


def report():
    rows = []
    bound = []
    chains = []
    for key, target in SELECTED.items():
        for t in range(ORIGINAL[key], target):
            q = trial(key, t, -80, 24, 30, "extreme", "cross")
            assert q["hits"]
            bound.append([key, t, q["hits"][0]])
        for mode in ("normal", "extreme"):
            for off in STARTS:
                for t in (ORIGINAL[key], target):
                    for r, d, route in [(0, 0, "idle")] + [
                        (r, d, "cross") for r, d in CONDITIONS
                    ]:
                        q = trial(key, t, off, r, d, mode, route)
                        if t == target and route == "cross":
                            assert not q["hits"]
                        rows.append(q)
    for v in "ABC":
        for mode in ("normal", "extreme"):
            for off in (-80, 80):
                for r, d, idle in [(0, 0, True)] + [
                    (r, d, False) for r, d in CONDITIONS
                ]:
                    for version in ("baseline", "shared"):
                        for route in ["far"] if idle else ["far", "near"]:
                            chains.append(
                                chain(v, version, mode, off, r, d, idle, route)
                            )
    print("trials", len(rows), "chain", len(chains), flush=True)
    out = ROOT / "evidence/boss-geometry/xbalanque-timing-candidate.json"
    out.write_text(
        json.dumps(
            dict(candidate=SELECTED, single=rows, boundary=bound, chains=chains),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + "\n",
        encoding="utf8",
    )


if __name__ == "__main__":
    report()
