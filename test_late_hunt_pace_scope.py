"""Keep the two pace trials separate and verify a respawn over real portal travel."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from math import ceil
from pathlib import Path

from runtime import ROOT, runtime
from test_earned_hunts import CHASE
from tools.waypoint_test import TrailWalk


def main(seeds, output):
    config = json.loads((ROOT / "content/hunt-pace-trial.json").read_bytes())
    graph = json.loads((ROOT / "content/story-graph.json").read_bytes())
    exits = {row["id"]: row["exits"] for row in graph["nodes"]}
    edges = {(start, gate["to"]): gate for start, gates in exits.items() for gate in gates}
    entry = next(row for row in json.loads(seeds.read_bytes()) if row['level'] == 160)
    raw = Path(entry['file']).read_bytes()
    assert sha256(raw).hexdigest() == entry['sha256']
    seed = json.loads(raw)
    scope = {}
    for mode in (None, "combined", "late-respawn", "late-patrol", "late-combined"):
        lua, core = runtime(hunt_pace_trial=mode)
        rows = {}
        rules = config["lateFields" if mode and mode.startswith("late-") else "fields"] if mode else {}
        for node in (*config["fields"], *config["lateFields"], "aurora-steam-channel"):
            state = core.restore(lua.table_from(seed, recursive=True), 12)
            core.enterStoryNode(state, node)
            trial = core.frame(state, "sprite", "legacy").huntPaceTrial
            rule = rules.get(node)
            if trial is None:
                assert mode is None
            expect_respawn = bool(rule and mode.removeprefix("late-") in ("combined", "respawn"))
            expect_patrol = bool(rule and mode.removeprefix("late-") in ("combined", "patrol"))
            assert (trial.respawnSeconds if trial else None) == (24 if expect_respawn else None), (mode, node)
            actual = [trial.patrolLeft, trial.patrolRight] if trial and trial.patrolLeft is not None else None
            assert actual == (rule["patrol"] if expect_patrol else None), (mode, node)
            ordinary = [e for e in state.enemies.values() if e.expRole == "normal" or not (e.expRole or e.storyName)]
            assert ordinary
            if expect_respawn:
                assert all(e.respawnSeconds == 24 for e in ordinary)
            else:
                assert all(e.respawnSeconds != 24 for e in ordinary)
            rows[node] = {"respawnOverride": 24 if expect_respawn else None, "patrol": actual}
        scope[mode or "standard"] = rows

    roundtrips = {}
    for mode in (None, "late-combined"):
        lua, core = runtime(hunt_pace_trial=mode)
        state = core.restore(lua.table_from(seed, recursive=True), 12)
        trail = TrailWalk(lua, core, state, edges, exits)
        trail.cross("aurora-ice-cut")
        core.action(state, "hold_ally_fire")
        enemy = min((e for e in state.enemies.values() if e.y == 480), key=lambda e: abs(e.x - trail.actor.x))
        claim = state.progression.killXp
        assert lua.eval(CHASE)(core, state, enemy)
        assert enemy.hp == 0 and state.progression.killXp > claim
        respawn, spawn = round(enemy.respawn), enemy.spawnId
        earned = state.progression.killXp - claim
        trail.cross("white-pass-station")
        trail.cross("aurora-ice-cut")
        same = next(e for e in state.enemies.values() if e.spawnId == spawn)
        waiting = same.respawn
        if mode:
            assert 0 < waiting < 24 and same.hp == 0
            for _ in range(ceil(waiting * 60) + 1):
                core.step(state, 1/60, trail.idle)
        assert same.hp == same.maxhp
        assert respawn == (24 if mode else 6)
        roundtrips[mode or "standard"] = dict(respawnSeconds=respawn, waitOnReentry=round(waiting, 2), killExp=earned)
    assert roundtrips["standard"]["killExp"] == roundtrips["late-combined"]["killExp"]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(dict(seedSha256=entry['sha256'], scope=scope, portalRoundTrips=roundtrips),
                                 ensure_ascii=False, indent=2) + '\n', encoding="utf8")
    print(roundtrips)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--seeds', required=True, type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'work/late-hunt-pace/trial-scope.json')
    args = parser.parse_args()
    main(args.seeds, args.output)
