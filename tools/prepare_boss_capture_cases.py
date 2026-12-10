"""Join the current battle registries and verify saved Lv20–200 standard journey checkpoints."""

from argparse import ArgumentParser
from pathlib import Path
import json, hashlib

ROOT = Path(__file__).resolve().parents[1]


def read(p):
    return json.loads(p.read_bytes())


def lua(v):
    if isinstance(v, dict):
        return "{" + ",".join("[" + lua(k) + "]=" + lua(x) for k, x in v.items()) + "}"
    if isinstance(v, list):
        return "{" + ",".join(lua(x) for x in v) + "}"
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, bool):
        return str(v).lower()
    if v is None:
        return "nil"
    return str(v)


def build(out, journey):
    content = lambda n: read(ROOT / "content" / n)
    graph = content("story-graph.json")
    nodes = {n["id"]: n for n in graph["nodes"]}
    weekly = {x["id"]: x for x in content("weekly-boss-spawns.json")["weeklyBosses"]}
    stygian = content("stygian-matches.json")["matches"]
    known = {
        x["id"]: x
        for x in content("encounters.json")["encounters"]
        if x["kind"] == "weekly"
    }
    declared = {x["id"]: x for x in content("stygian-encounters.json")["encounters"]}
    assert (
        len(known) == 16
        and set(known) == set(weekly)
        and len(declared) == 7
        and set(declared) == set(stygian)
    )
    manifest = read(
        journey / "work/current-standard-qa/evidence/standard-campaign-checkpoints.json"
    )
    seeds = {}
    proof = {}
    for item in manifest["checkpoints"]:
        path = journey / item["saveFile"]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert digest == item["saveSha256"]
        data = read(path)
        lv = data["progression"]["level"]
        assert lv == item["level"]
        seeds[lv] = data
        proof[lv] = dict(path=item["saveFile"], sha256=digest)
    cases = []
    for kind, specs, roster in [
        ("weekly", weekly, known),
        ("stygian", stygian, declared),
    ]:
        for key, s in specs.items():
            node = s["node"]
            links = [
                (n["id"], e)
                for n in nodes.values()
                for e in n.get("exits", [])
                if e["to"] == node
            ]
            assert links, (key, node)
            q = next(
                (
                    q
                    for q in graph["quests"]
                    if q.get("target") == s.get("storyChallenge")
                    and s.get("storyChallenge")
                ),
                None,
            )
            lv = (
                s["level"]
                if kind == "weekly"
                else next(m["level"] for m in s["modes"] if m["id"] == "extreme")
            )
            seed = max(k for k in seeds if k <= lv)
            origin, e = links[0]
            cases.append(
                dict(
                    id=key,
                    controller=s.get("controller", key),
                    name=roster[key]["name"],
                    kind=kind,
                    node=node,
                    arena=nodes[node]["name"],
                    origin=origin,
                    originName=nodes[origin]["name"],
                    gateX=e["x"],
                    gateY=e.get("y", 480),
                    minLevel=e.get("minLevel"),
                    hub=q["hub"] if q else s.get("hub", origin),
                    quest=q["id"] if q else None,
                    level=lv,
                    seed=seed,
                    entity=s["entity"],
                    mode="standard" if kind == "weekly" else "extreme",
                )
            )
    assert len({c["node"] for c in cases}) == len({c["id"] for c in cases}) == 23
    out.mkdir(exist_ok=True, parents=True)
    (out / "cases.json").write_text(
        json.dumps(dict(cases=cases, earnedSeeds=proof), ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf8",
    )
    used = {c["seed"] for c in cases}
    seedcode = (
        "local bossCaptureSeeds={\n"
        + ",\n".join(
            "[" + str(l) + "]=function()return " + lua(seeds[l]) + " end"
            for l in sorted(used)
        )
        + "\n}\n"
    )
    (out / "cases.lua").write_text(
        seedcode + "local bossCaptureCases=" + lua(cases) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("journey", type=Path)
    a = p.parse_args()
    build(a.out, a.journey)
