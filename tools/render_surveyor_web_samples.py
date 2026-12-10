"""Render recorded full Web frames in the lab's own Chrome canvas."""
import argparse
import hashlib
import json
from pathlib import Path

from playwright.sync_api import sync_playwright


def save(directory, frame):
    boss = frame.get("weeklyBoss") or {}
    if boss.get("id") != "original-tide-surveyor":
        return
    directory.mkdir(exist_ok=True, parents=True)
    if frame.get("storyGraph") and not (directory / "opening-graph.json").exists():
        (directory / "opening-graph.json").write_text(json.dumps({
            "storyGraph":frame["storyGraph"], "storyGraphRevision":frame["storyGraphRevision"]
        }, ensure_ascii=False, separators=(",",":")), "utf8")
    move, tick = boss.get("move"), boss.get("tick")
    if move is None or tick is None:
        return
    actor = frame["actors"][0]
    wanted = {"TS01":(12,36), "TS02":(58,70), "TS03":(62,77)}
    if move not in wanted or not wanted[move][0] <= tick <= wanted[move][1]:
        return
    if move == "TS03" and actor["y"] >= 440:
        return
    path = directory / f"{move}.json"
    if not path.exists():
        path.write_text(json.dumps(frame, ensure_ascii=False, separators=(",",":")),"utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab_url")
    parser.add_argument("frames", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    evidence = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])
        try:
            for move in ("TS01","TS02","TS03"):
                raw = (args.frames / f"{move}.json").read_bytes()
                frame=json.loads(raw)
                graph = json.loads((args.frames/"opening-graph.json").read_bytes())
                assert graph["storyGraphRevision"] == frame["storyGraphRevision"]
                payload = json.dumps({**frame, **graph},ensure_ascii=False).encode()
                boss=frame["weeklyBoss"]
                tiles=[d for d in frame["draws"] if d.get("source")=="tide-surveyor-source-v1.png"]
                assert tiles and boss["move"] == move and boss["zones"]
                page = browser.new_page(viewport={"width":1280,"height":920})
                page.route("**/api/frame",lambda route:route.fulfill(content_type="application/json",body=payload))
                page.goto(args.lab_url)
                page.wait_for_function("t => window.lab?.frame?.t === t", arg=frame["t"],timeout=90000)
                canvas=page.locator("#game,canvas").first
                canvas.screenshot(path=str(args.out / f"{move}.png"))
                actor=frame["actors"][0]
                evidence.append({"move":move,"moveTick":boss["tick"],"time":frame["t"],"stage":boss["stage"],
                    "zones":boss["zones"],"actor":{k:actor[k] for k in ("x","y","hp","maxhp")},
                    "bossHp":boss["hp"],"sourceSprites":len(tiles),"frameSha256":hashlib.sha256(raw).hexdigest()})
                page.close()
        finally:
            browser.close()
    (args.out/"frames.json").write_text(json.dumps(evidence,indent=2)+"\n","utf8")


if __name__ == "__main__":
    main()
