"""Pilot an alternate offensive rotation through real headless Web frame requests."""

import argparse
import gzip
import hashlib
import json
import sys
import threading
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("formal", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--seed-index", type=int, default=0)
    p.add_argument("--policy", default="platform-physical")
    p.add_argument("--latency", type=int, choices=(0, 15, 30), default=0)
    p.add_argument("--candidate-cues", action="store_true")
    p.add_argument("--visual-reaction", type=int, choices=(15, 24), default=24)
    a = p.parse_args()
    root = a.source.resolve()
    sys.argv = ["bench", "--game-root", str(root)]
    sys.path.insert(0, str(root / "tools"))
    import measure_p2_boss_web as b

    with gzip.open(a.formal / "p2-andrius-expert.jsonl.gz", "rt", encoding="utf8") as f:
        formal_rows = list(map(json.loads, f))
    baseline = formal_rows[0]
    raw_key = f"maple-boss-benchmark:{7244183 + a.seed_index}".encode("ascii")
    selected_seed = (
        1 + int.from_bytes(hashlib.sha256(raw_key).digest()[:8], "big") % 2147483646
    )
    existing = next((r for r in formal_rows if r["seed"] == selected_seed), None)
    if a.seed_index >= 30:
        assert existing is None
    for key, digest in baseline["sources"].items():
        if not key.startswith("policy/"):
            assert hashlib.sha256((root / key).read_bytes()).hexdigest() == digest, key
    driver = (
        Path(__file__)
        .with_name("andrius_platform_inputs.js")
        .read_text(encoding="utf-8-sig")
    )
    if a.policy == "display-defence":
        defence = Path(__file__).with_name("andrius_display_defence.js").read_text(encoding="utf-8-sig")
        driver = driver.replace("({sid,seed,policy})", "({sid,seed,policy,reaction,lag})")
        driver = driver.replace(" while(true){", " const defence = (" + defence + ")(reaction,lag);\n while(true){")
        driver = driver.replace("  const key=high?", "  defence.apply({w,a,ticks,input,actions});\n  const key=high?")
        driver = driver.replace("return {seed,policy,first,end", "return {defenceLog:defence.log,seed,policy,first,end")
    class WarningFrames(b.Quiet):
        def send_json(self, status, result, ranking_cookie=None, *, frame=False):
            if frame and result.get("weeklyBoss") and a.policy == "display-defence":
                boss = result["weeklyBoss"]
                boss["cueDraws"] = [
                    [d["x"], d["y"], d["w"], d["h"], d["color"]]
                    for d in result.get("draws", [])
                    if d.get("kind") == "rect"
                    and d.get("color") in {"#74ddff", "#b9f4d966", "#b9f4d9"}
                    and (d.get("h") == 3 or (d.get("w"), d.get("h")) == (12, 48))
                ]
            return super().send_json(status, result, ranking_cookie, frame=frame)
    with (
        b.LabServer(
            ("127.0.0.1", 0),
            WarningFrames,
            daily_path=":memory:",
            ranking_path=":memory:",
            p2_trial=True,
        ) as host,
        b.sync_playwright() as pw,
    ):
        threading.Thread(target=host.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(
            channel="chrome", headless=True, args=["--disable-gpu"]
        )
        try:
            page = browser.new_page()
            page.route(
                "**/__probe__",
                lambda route: route.fulfill(
                    status=200,
                    body="<title>Andrius input probe</title>",
                    content_type="text/html",
                ),
            )
            page.goto(f"http://127.0.0.1:{host.server_port}/__probe__")
            sid = page.evaluate(
                "async()=>(await(await fetch('/api/frame',{method:'POST',body:JSON.stringify({steps:0})})).json()).session"
            )
            entry = next(e for e in b.roster() if e["bossId"] == "boss-29020101")
            seed = selected_seed
            with b.LOCK:
                setup = b.prepare(sid, b.CASES["andrius"], entry, "p2", seed)
                if a.candidate_cues:
                    instance = b.SESSIONS[sid]
                    _, spec = instance["core"].currentWeeklyBoss(instance["state"])
                    for move, old, new in [("WA04", 42, 24), ("WA05", 54, 24),
                                           ("WA08", 60, 26), ("WA09", 72, 71)]:
                        assert spec.moves[move].lock == old
                        spec.moves[move].lock = new
            execute = driver
            if a.latency:
                transport = (
                    Path(__file__)
                    .with_name("andrius_delay_transport.js")
                    .read_text(encoding="utf-8-sig")
                )
                execute = (
                    "async opts=>{const lag="
                    + str(a.latency)
                    + ";"
                    + transport
                    + ";const result=await ("
                    + driver
                    + ")(opts); return {...result,deliveries,deliveredActions};}"
                )
            row = page.evaluate(execute, {"sid": sid, "seed": seed, "policy": a.policy, "reaction": a.visual_reaction, "lag": a.latency})
            row.update(
                setup=setup,
                baseline=(
                    {
                        "hp": existing["result"]["bossHp"],
                        "ticks": existing["result"]["elapsedTicks"],
                    }
                    if existing
                    else None
                ),
                index=a.seed_index,
                lagTicks=a.latency,
                candidateCues=a.candidate_cues,
                reactionTicks=a.visual_reaction if a.policy == "display-defence" else None,
                codeSha256=hashlib.sha256(driver.encode()).hexdigest(),
                game=baseline["sources"],
            )
            a.out.parent.mkdir(parents=True, exist_ok=True)
            a.out.write_text(
                json.dumps(row, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
            )
            print(
                row["end"],
                row["ticks"],
                row["remaining"],
                row["milestones"],
                row["dps"],
                flush=True,
            )
        finally:
            browser.close()
            host.shutdown()


if __name__ == "__main__":
    main()
