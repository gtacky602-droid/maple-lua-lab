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
    a = p.parse_args()
    root = a.source.resolve()
    sys.argv = ["bench", "--game-root", str(root)]
    sys.path.insert(0, str(root / "tools"))
    import measure_p2_boss_web as b

    with gzip.open(a.formal / "p2-andrius-expert.jsonl.gz", "rt", encoding="utf8") as f:
        baseline = list(map(json.loads, f))[a.seed_index]
    for key, digest in baseline["sources"].items():
        if not key.startswith("policy/"):
            assert hashlib.sha256((root / key).read_bytes()).hexdigest() == digest, key
    driver = (
        Path(__file__)
        .with_name("andrius_platform_inputs.js")
        .read_text(encoding="utf-8-sig")
    )
    with (
        b.LabServer(
            ("127.0.0.1", 0),
            b.Quiet,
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
            seed = baseline["seed"]
            with b.LOCK:
                setup = b.prepare(sid, b.CASES["andrius"], entry, "p2", seed)
            row = page.evaluate(driver, {"sid": sid, "seed": seed, "policy": a.policy})
            row.update(
                setup=setup,
                baseline={
                    "hp": baseline["result"]["bossHp"],
                    "ticks": baseline["result"]["elapsedTicks"],
                },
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
