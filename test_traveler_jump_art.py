"""Check the poses emitted by Lua through jumps, drops, and landings."""
import json
from pathlib import Path
import sys

from PIL import Image

from runtime import ROOT, native, runtime
from test_coop_local import expand_rectangles

ATLAS = "traveler-air-atlas-v1.png"
POSES = ("lift", "apex", "fall", "land")
PROFILES = ("legacy", "h48c32", "h32c16")


def pose_commands(core, state):
    frame = core.frame(state, "sprite", "legacy")
    return [d for d in frame.draws.values() if d.source == ATLAS]


def simulate(lua, core, side, held_ticks, *, upper_drop=False, visit=None):
    state = core.new(16)
    core.action(state, "campaign")
    hero = state.actors[1]
    hero.x = 450
    run = lua.table_from({side: True})
    hold = lua.table_from({side: True, "jump": True})
    if upper_drop:
        hero.y = 340
    trace = []
    for tick in range(100):
        if tick == 9:
            core.action(state, "drop" if upper_drop else "jump")
        core.step(state, 1 / 60, hold if 9 <= tick < 9 + held_ticks else run)
        if visit:
            visit(state, hero)
        trace.append((hero.x, hero.y, hero.vy, hero.ground, hero.dir, hero.runDistance,
                      hero.buffer, hero.coyote, hero.drop, state.camera, state.hits, state.returns))
    return trace


def check():
    lua, core = runtime()
    checked = {}
    traces = {}
    with Image.open(ROOT / "assets" / ATLAS) as image:
        alpha = image.getchannel("A")
        assert image.size == (448, 204) and alpha.getextrema() == (0, 255)
        for side in ("left", "right"):
            for index, pose in enumerate(POSES):
                art = core.travelerAirArt[side][pose]
                x, y, w, h = art.box.values()
                foot = x + art.anchorX * w
                assert foot == index * 112 + 56
                assert y+h == (96 if side == "right" else 198)
                assert alpha.crop((x, y, x+w, y+h)).getbbox() == (0, 0, w, h)

    for side in ("left", "right"):
        by_box = {tuple(art.box.values()): pose for pose, art in core.travelerAirArt[side].items()}
        for label, ticks in (("tap", 1), ("hold", 60), ("drop", 0)):
            seen = []
            heights = []
            recovered = False

            def visit(state, hero):
                nonlocal recovered
                draws = pose_commands(core, state)
                if not draws:
                    assert hero.ground
                    recovered |= "land" in seen
                    return
                draw, = draws
                pose = by_box[tuple(draw.box.values())]
                assert (draw.x, draw.y, draw.flip) == (hero.x-state.camera, hero.y, False)
                assert (pose == "land") == hero.ground
                if pose == "land":
                    heights.append(draw.h)
                if pose in seen:
                    return
                seen.append(pose)
                for profile in PROFILES:
                    plain = core.frame(state, "rect", profile)
                    state.packRectArt = True
                    packed = core.frame(state, "rect", profile)
                    state.packRectArt = None
                    assert list(expand_rectangles(native(packed))) == native(plain.draws)

            trace = simulate(lua, core, side, ticks, upper_drop=label == "drop", visit=visit)
            traces[side + "-" + label] = trace
            assert seen == (["fall", "land"] if label == "drop" else list(POSES))
            assert recovered and heights[0] < heights[-1] <= heights[0] + 5
            checked[side + "-" + label] = dict(poses=seen, landingTicks=len(heights))

    # The remote landing age comes from the peer, not from the viewer's clock.
    host, peer = core.new(16), core.new(16)
    for state in (host, peer):
        core.action(state, "story_start")
    peer.t = host.t + 3
    room = core.newCoop(host)
    core.attachCoop(room, host, None)
    member = core.attachCoop(room, peer, None)
    member.input = lua.table_from({"right": True, "jump": True})
    core.action(peer, "jump")
    peer_poses = set()
    for _ in range(100):
        core.stepCoop(room, 1/60)
        local, remote = pose_commands(core, peer), pose_commands(core, host)
        assert len(local) == len(remote)
        if local:
            assert remote[0].opacity == .78
            assert tuple(remote[0].box.values()) == tuple(local[0].box.values())
            assert remote[0].y == local[0].y
            peer_poses.add(tuple(remote[0].box.values()))
    assert len(peer_poses) == 4
    return (dict(byInput=checked, packedComparisons=sum(len(x["poses"]) for x in checked.values())*3,
                 coOpPeerPoses=len(peer_poses), sameActorFootAnchor=True), traces)


if __name__ == "__main__":
    proof, _ = check()
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_text(json.dumps(proof, indent=2) + "\n", encoding="utf8")
    print(proof)
