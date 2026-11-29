"""Sample actual campaign jump poses and foot positions at 20 Hz."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runtime import ROOT, runtime

lua, core = runtime()
result = {}
def box_key(draw):
    return tuple(draw.box.values())


for side in ("right", "left"):
    phases = {art.source: index for index, art in core.travelerRunArt[side].items()}
    airborne = {tuple(art.box.values()): pose for pose, art in core.travelerAirArt[side].items()}
    result[side] = {}
    for motion, held_ticks in (("tap", 1), ("hold", 60)):
        state = core.new(16)
        core.action(state, "campaign")
        actor = state.actors[1]
        actor.x = 450
        samples = []
        landed = None
        for tick in range(90):
            if tick == 9:
                core.action(state, "jump")
            core.step(state, 1 / 60, lua.table_from({side: True, "jump": 9 <= tick < 9 + held_ticks}))
            if actor.jumpLandAt is not None and landed is None:
                landed = tick
            if tick % 3:
                continue
            frame = core.frame(state, "sprite", "legacy")
            draw = next(d for d in frame.draws.values()
                        if d.source in phases or d.source == "traveler-air-atlas-v1.png")
            if not samples:
                ground = draw.y
                start = actor.x
            pose = phases[draw.source] if draw.source in phases else airborne[box_key(draw)]
            samples.append({"pose": pose, "height": round(draw.h, 3), "lift": round(ground - draw.y, 2),
                            "distance": round(actor.x - start, 2), "ground": bool(actor.ground)})
            if landed is not None and tick >= landed + 12:
                break
        assert samples[-1]["ground"] and any(not s["ground"] for s in samples)
        assert {"lift", "apex", "fall", "land"} <= {sample["pose"] for sample in samples}
        assert isinstance(samples[-1]["pose"], int)
        result[side][motion] = samples
    assert max(s["lift"] for s in result[side]["hold"]) > max(s["lift"] for s in result[side]["tap"])
(ROOT / "content/traveler-jump-preview.json").write_text(json.dumps(result, separators=(",", ":")) + "\n")
