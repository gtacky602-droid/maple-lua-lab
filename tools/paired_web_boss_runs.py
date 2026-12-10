"""Replay the archived mixed seeds and send the original frame controls to the candidate."""

import argparse
import gzip
import hashlib
import json
import threading
import time
from pathlib import Path

from measure_web_boss_combat import (
    BUILD,
    HARNESS_ROOT,
    LOCK,
    SESSIONS,
    LabServer,
    Quiet,
    roster,
    setup,
    sync_playwright,
)

# Every weekly or Stygian controller with a changed telegraph/attack display in R474–R496.
BOSSES = {
    "dvalin": "boss-29010101",
    "azhdaha": "boss-29040101",
    "knave": "boss-29091001",
    "heretic": "boss-29150101",
    "surveyor": "original-tide-surveyor",
    "shouki": "boss-29070101",
    "raiden": "boss-29060201",
    "signora": "boss-29050101",
    "gate": "boss-29122000",
    "rerir": "rerir",
    "beidou": "beidou",
}
FIELDS = (
    "bossId",
    "kind",
    "skill",
    "gear",
    "party",
    "seed",
    "elapsedTicks",
    "outcome",
    "deathCause",
    "actorHp",
    "bossHp",
    "opening",
    "moves",
    "phases",
    "casts",
    "outgoing",
    "outgoingHits",
    "hurtEvents",
    "mechanicInputs",
    "setup",
)


def pack(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def runs(tape):
    for n, *command in tape:
        for _ in range(n):
            yield command


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game-root", type=Path, required=True)
    p.add_argument("--archive", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--stage", choices=["r473", "r496"], required=True)
    p.add_argument("--shard", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--limit", type=int)
    p.add_argument("--select", nargs="+", choices=sorted(BOSSES))
    p.add_argument(
        "--yield-file",
        type=Path,
        help="Exit after a completed battle if another PC task needs the memory",
    )
    p.add_argument(
        "--trace-archived-losses",
        action="store_true",
        help="Replay only archived defeats and retain the final damage and return events",
    )
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    expected = (
        "a8dfdf205cc11fd1861578aad703291782ee3253"
        if args.stage == "r473"
        else "1ad47b56ce4d31ae2b1591c069f963308b9f2843"
    )
    assert BUILD == expected, (BUILD, expected)
    register = json.loads(
        (
            HARNESS_ROOT
            / "evidence/web-boss-calibration-r473/mixed-source-receipts.json"
        ).read_bytes()
    )
    cases = {case["bossId"]: case for case in roster()}
    selected = {BOSSES[k] for k in args.select or BOSSES}
    jobs = []
    for source in register:
        file = args.archive / source["file"]
        data = file.read_bytes()
        assert hashlib.sha256(data).hexdigest() == source["sha256"]
        archived = [json.loads(line) for line in data.splitlines()]
        assert len(archived) == source["attempts"]
        jobs.extend(row for row in archived if row["bossId"] in selected)
    indexed = [(i, j) for i, j in enumerate(jobs) if i % args.workers == args.shard]
    if args.trace_archived_losses:
        indexed = [(i, row) for i, row in indexed if row["outcome"] == "loss"]
    if args.limit:
        indexed = indexed[: args.limit]
    driver = (HARNESS_ROOT / "tools/web_boss_driver.js").read_text(encoding="utf8")
    wrapper = (HARNESS_ROOT / "tools/paired_web_boss_inputs.js").read_text(
        encoding="utf8"
    )
    assert wrapper.count("DRIVER_PLACEHOLDER") == 1
    script = wrapper.replace("DRIVER_PLACEHOLDER", driver)
    previous = {}

    def file(stage):
        return args.out / f"{stage}-{args.shard:02}.ndjson.gz"

    def records(path):
        if not path.exists():
            return {}
        with gzip.open(path, "rt", encoding="utf8") as fp:
            return {row["index"]: row for row in map(json.loads, fp)}

    if args.stage == "r496":
        previous = records(file("r473"))
    complete = records(file(args.stage))
    start = time.monotonic()
    with (
        LabServer(
            ("127.0.0.1", 0), Quiet, daily_path=":memory:", ranking_path=":memory:"
        ) as server,
        sync_playwright() as pw,
    ):
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(
            channel="chrome", headless=True, args=["--disable-gpu"]
        )
        try:
            page = browser.new_page(viewport={"width": 1200, "height": 940})
            page.goto(f"http://127.0.0.1:{server.server_port}/")
            page.wait_for_function("window.lab?.frame", timeout=60000)
            page.evaluate("window.requestAnimationFrame = () => 0")
            page.wait_for_timeout(450)
            for i, ref in indexed:
                if args.yield_file and args.yield_file.exists():
                    raise SystemExit(75)
                if i in complete:
                    continue
                case = cases[ref["bossId"]]
                sid = page.evaluate(
                    "async () => (await(await fetch('/api/frame',{method:'POST',body:JSON.stringify({steps:0})})).json()).session"
                )
                try:
                    settings = setup(
                        sid, case, ref["gear"], ref["party"], ref["seed"], True, False
                    )
                    opts = dict(
                        **case,
                        timingProfile=None,
                        collectMoths=True,
                        eventTrace=args.trace_archived_losses,
                        compactFrames=True,
                        skill=ref["skill"],
                        gear=ref["gear"],
                        party=ref["party"],
                        readMechanics=True,
                        seed=ref["seed"],
                        sid=sid,
                        maxTicks=ref["maxTicks"],
                    )
                    response = page.evaluate(
                        script,
                        {
                            "options": opts,
                            "tape": previous[i]["tape"] if previous else None,
                        },
                    )
                    attempt = response["attempt"]
                    attempt["setup"] = settings
                    if args.stage == "r473":
                        for row in (attempt, ref):
                            for names in ("keys", "bossKeys"):
                                row["opening"][names].sort()
                        diff = [k for k in FIELDS if attempt[k] != ref[k]]
                        assert not diff, (i, ref["bossId"], diff)
                    else:
                        assert settings == ref["setup"], (i, "loadout changed")
                        assert all(
                            a == b
                            for a, b in zip(
                                runs(previous[i]["tape"]), runs(response["tape"])
                            )
                        ), (i, "different controls")
                    response.update(index=i, build=BUILD)
                    with gzip.open(
                        file(args.stage), "at", encoding="utf8", compresslevel=4
                    ) as stream:
                        stream.write(pack(response) + "\n")
                    if len(complete) % 20 == 0:
                        print(
                            args.stage,
                            args.shard,
                            len(complete) + 1,
                            "/",
                            len(indexed),
                            round(time.monotonic() - start, 1),
                            flush=True,
                        )
                    complete[i] = True
                finally:
                    with LOCK:
                        SESSIONS.pop(sid, None)
        finally:
            browser.close()
            server.shutdown()


if __name__ == "__main__":
    main()
