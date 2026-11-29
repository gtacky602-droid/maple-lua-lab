"""Replay authored overworld spawns with the normal contact and rendering paths."""
import json

from experience import LEVELS
from runtime import ROOT, native, runtime
from test_coop_local import expand_rectangles

# Use a real story spawn for each of the land-based enemy art entries.
ENCOUNTERS = {
    'hydro-slime': ('nod-north-spruce-shelves', 'nod-north-spruce-shelves-1'),
    'hilichurl': ('inazuma-outer-shore', 'inazuma-outer-shore-1'),
    'ruin-guard': ('branch-hunt-64824-pocket-2', 'branch-hunt-64824-pocket-2-1'),
    'nobushi': ('sites-hunt-12778', 'sites-hunt-12778-1'),
    'treasure-scout': ('liyue-quarry-scree', 'liyue-quarry-scree-1'),
    'armored-crab': ('fontaine-beryl-bank', 'fontaine-beryl-bank-1'),
    'sternshield-crab': ('fontaine-beryl-foothills', 'fontaine-beryl-foothills-3'),
    'frostarm-lawachurl': ('dragonspine-depth', 'dragonspine-depth-1'),
    'dendro-fungus': ('sumeru-north-forest-floor', 'sumeru-north-forest-floor-3'),
    'grounded-geoshroom': ('sumeru-north-forest-floor', 'sumeru-north-forest-floor-1'),
    'hunter-seeker': ('natlan-east-valley-rocks', 'natlan-east-valley-rocks-1'),
    'fanged-beast': ('natlan-terrace-red-clay', 'natlan-terrace-red-clay-1'),
    'geovishap': ('branch-hunt-64835-pocket-2', 'branch-hunt-64835-pocket-2-1'),
    'fatui-skirmisher-cryogunner': ('sites-hunt-7218', 'sites-hunt-7218-1'),
    'fatui-skirmisher-pyroslinger': ('sites-hunt-68347', 'sites-hunt-68347-41'),
    'tainted-water-spouting-phantasm': ('fontaine-beryl-foothills', 'fontaine-beryl-foothills-1'),
    'tainted-water-splitting-phantasm': ('sites-hunt-50034-pocket-1', 'sites-hunt-50034-pocket-1-guardian'),
    'anemo-slime': ('sites-hunt-7111', 'sites-hunt-7111-41'),
    'pyro-slime': ('natlan-terrace-red-clay', 'natlan-terrace-red-clay-3'),
    'cryo-slime': ('nod-west-frost-slope', 'nod-west-frost-slope-1'),
    'sled-maintenance-cart': ('snow-rail-transfer', 'snow-rail-cart-1'),
    'snow-mantle-beetle': ('nod-west-frost-slope', 'nod-west-frost-slope-3'),
    'sail-shell-crawler': ('aurora-steam-channel', 'aurora-steam-channel-1-2'),
    'pebble-courier': ('dawn-glass-ridge', 'dawn-glass-ridge-1-1'),
    'frost-pioneer-commander': ('frost-commander-first-wave', 'frost-console-first-commander-west'),
    'fatui-frost-operative': ('sites-hunt-63738-pocket-1', 'sites-hunt-63738-pocket-1-guardian'),
    'fatui-wind-operative': ('fontaine-field', 'fontaine-field-fatui-wind-operative'),
    'primordial-bathysmal-vishap': ('enkanomiya-depth', 'enkanomiya-depth-primordial-bathysmal-vishap'),
    'oprichniki-fireblade-shock-trooper': ('nod-field', 'nod-field-oprichniki-fireblade-shock-trooper'),
}


def fixture(lua, core, species):
    node, spawn = ENCOUNTERS[species]
    state = core.new(12)
    core.action(state, "story_start")
    core.grantExp(state, LEVELS[144]["maple_reference_total_exp_to_reach"], "quest")
    if species == "frost-pioneer-commander":
        state.story.quests["frost-commander-console-test"] = lua.table(status="active", count=1, cycles=0)
    core.enterStoryNode(state, node)
    enemy = next(e for e in state.enemies.values() if e.spawnId == spawn)
    assert enemy.art == species and not enemy.custom and not enemy.storyDrawn
    state.enemies = lua.table_from([enemy])
    state.actors[2].hp = 0
    enemy.cd = .05
    return state, enemy


def simulate(lua, core, species, direction, visit=None):
    state, enemy = fixture(lua, core, species)
    idle = lua.table()
    actor = state.actors[1]
    actor.inv = 0
    trace = []
    struck = None
    previous_warning = 0
    for tick in range(95):
        if tick == 82:
            enemy.hp, enemy.respawn = 0, .08
        actor.x, actor.y, actor.vy, actor.ground = enemy.x+direction*42, enemy.y, 0, True
        core.step(state, 1/60, idle)
        if previous_warning > 0 and enemy.warning <= 0 and struck is None:
            struck = tick
        previous_warning = enemy.warning
        if visit:
            visit(state, enemy, tick, struck)
        trace.append((enemy.x, enemy.y, enemy.warning, enemy.cd, enemy.hp,
                      actor.x, actor.y, actor.hp, state.returns, state.kills, state.mora,
                      native(state.events), native(state.story.quests)))
    assert struck is not None and min(row[7] for row in trace) < trace[0][7], species
    assert trace[82][4] == 0 and trace[-1][4] == enemy.maxhp
    return trace


def draw_body(lua, core, state, enemy, mode, profile, packed=False):
    frame = lua.table(draws=lua.table())
    if packed:
        frame.rectBatches = lua.table()
        frame.rectIndex = lua.table()
    core.drawEnemyIdleArt(frame, state, enemy, mode, profile)
    return dict(draws=native(frame.draws), rectBatches=native(frame.rectBatches) if packed else [])


def check():
    lua, core = runtime()
    assert set(ENCOUNTERS) == {name for name, layout in core.enemyArtLayout.items() if not layout.habitats}
    results = {}
    for species, (node, _) in ENCOUNTERS.items():
        outcomes = {}
        for direction in (-1, 1):
            poses = {}
            counts = {}

            def visit(state, enemy, tick, struck):
                if tick == 0:
                    phase = "idle"
                elif tick == 23:
                    phase = "windup"
                elif tick == struck:
                    phase = "contact"
                elif struck is not None and tick == struck+17:
                    phase = "recovery"
                elif tick == 90:
                    phase = "respawn"
                else:
                    return
                if phase in ("idle", "respawn"):
                    assert enemy.contactFacing is None and enemy.contactMotionAge is None
                else:
                    assert enemy.contactFacing == direction
                frame = draw_body(lua, core, state, enemy, "sprite", "legacy")
                poses[phase] = [(round(d["x"]-(enemy.x-state.camera), 3), round(d["y"]-enemy.y, 3),
                                 round(d["w"], 3), round(d["h"], 3), d["flip"]) for d in frame["draws"]]
                if phase == "respawn":
                    return
                counts[phase] = {}
                for profile in ("legacy", "h48c32", "h32c16"):
                    raw = draw_body(lua, core, state, enemy, "rect", profile)
                    packed = draw_body(lua, core, state, enemy, "rect", profile, packed=True)
                    assert list(expand_rectangles(packed)) == raw["draws"], (species, phase, profile)
                    counts[phase][profile] = len(raw["draws"])

            trace = simulate(lua, core, species, direction, visit)
            assert len(set(tuple(pose) for pose in poses.values())) == 4, (species, direction)
            assert poses["idle"] == poses["respawn"], species
            outcomes["left" if direction < 0 else "right"] = {
                "impactTick": next(i for i,row in enumerate(trace) if row[7] < trace[0][7]),
                "phaseRectangles": counts,
                "contactPose": poses["contact"],
            }
        assert outcomes["left"]["contactPose"] != outcomes["right"]["contactPose"], species
        for result in outcomes.values():
            del result["contactPose"]
        results[species] = dict(node=node, **outcomes)
    return results


def check_coop():
    lua, core = runtime()
    host, enemy = fixture(lua, core, "hydro-slime")
    guest, _ = fixture(lua, core, "hydro-slime")
    room = core.newCoop(host)
    for state in (host, guest):
        member = core.attachCoop(room, state, None)
        member.input = lua.table()
    host.actors[1].x = enemy.x-240
    visitor = guest.actors[1]
    first_hp = visitor.hp
    for _ in range(70):
        visitor.x, visitor.y, visitor.ground, visitor.inv = enemy.x+40, enemy.y, True, 0
        core.stepCoop(room, 1/60)
        if visitor.hp < first_hp:
            assert enemy.contactFacing == 1 and enemy.contactMotionAge == 0
            break
    else:
        raise AssertionError("shared attack never hit the guest")
    sprites = []
    for viewer in (host, guest):
        frame = core.frame(viewer, "sprite", "legacy")
        draw = next(d for d in frame.draws.values() if d.source == core.enemyIdleArt["hydro-slime"].source)
        sprites.append((draw.x+viewer.camera, draw.y, draw.w, draw.h, draw.flip))
    assert sprites[0] == sprites[1]
    core.stepCoop(room, 1/60)
    assert 0 < enemy.contactMotionAge < .1
    enemy.hp, enemy.respawn = 0, .01
    core.stepCoop(room, 1/60)
    assert enemy.hp == enemy.maxhp and enemy.contactMotionAge is None and enemy.contactFacing is None


if __name__ == "__main__":
    import sys
    from pathlib import Path

    records = check()
    check_coop()
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_text(json.dumps(records, indent=2)+"\n", encoding="utf8")
    print(f"{len(records)} authored enemy sprites, both sides, three rectangle profiles")
