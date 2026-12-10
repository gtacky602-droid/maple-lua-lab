"""Paired full-fight headless Web trials on two tiers under six cue input profiles."""

import argparse, hashlib, itertools, json, threading
from pathlib import Path
from measure_web_boss_combat import (
    BUILD,
    HARNESS_ROOT,
    LabServer,
    Quiet,
    LOCK,
    SESSIONS,
    content,
    setup,
    sync_playwright,
    SKILLS,
    GEAR,
    PARTIES,
)


def seed_for(n):
    return (
        1
        + int.from_bytes(
            hashlib.sha256(f"maple-boss-benchmark:{n}".encode()).digest()[:8], "big"
        )
        % 2147483646
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game-root", type=Path)
    p.add_argument("--mode", choices=["normal", "extreme"], required=True)
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--seeds", type=int, default=5)
    p.add_argument("--field-gear-sources", action="store_true",
                   help="Use the field-verified loadouts instead of the original R471 timing-test loadouts.")
    p.add_argument("--tier-grid", action="store_true")
    p.add_argument("--grid-only", action="store_true")
    args = p.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    cfg = content("stygian-matches.json")["matches"]["xbalanque"]
    level = next(m["level"] for m in cfg["modes"] if m["id"] == args.mode)
    case = dict(
        kind="stygian",
        bossId="xbalanque",
        mode=args.mode,
        node=cfg["node"],
        level=level,
        entity=cfg["entity"],
    )
    driver = (HARNESS_ROOT / "tools/web_boss_driver.js").read_text(encoding="utf8")
    driver_hash = hashlib.sha256(driver.encode()).hexdigest()
    out = args.output / "attempts.ndjson"

    def key(row):
        return (row["mode"], row.get("gearSources", "explicit-role-legacy")) + tuple(
            row[k]
            for k in [
                "build",
                "driver",
                "skill",
                "gear",
                "party",
                "seed",
                "reaction",
                "delay",
            ]
        )

    seen = (
        set(key(json.loads(line)) for line in out.read_bytes().splitlines())
        if out.exists()
        else set()
    )
    focus = ("regular", "current") if args.mode == "normal" else ("expert", "advanced")
    profiles = (
        [focus] + [pair for pair in itertools.product(SKILLS, GEAR) if pair != focus]
        if args.tier_grid
        else [focus]
    )
    with (
        LabServer(
            ("127.0.0.1", args.port),
            Quiet,
            daily_path=":memory:",
            ranking_path=":memory:",
        ) as server,
        sync_playwright() as pw,
    ):
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(
            channel="chrome", headless=True, args=["--disable-gpu"]
        )
        try:
            page = browser.new_page()
            page.goto(f"http://127.0.0.1:{server.server_port}/")
            page.wait_for_function("window.lab?.frame", timeout=60000)
            page.evaluate("window.requestAnimationFrame=()=>0")
            page.wait_for_timeout(450)
            for index, (skill, gear), r, d, party in itertools.product(
                range(args.seeds), profiles, [15, 24], [0, 15, 30], PARTIES
            ):
                # Sample all six conditions in the two target cohorts; the separate grid uses one common seed.
                if (
                    (skill, gear) != focus
                    and index
                    or args.grid_only
                    and (skill, gear) == focus
                ):
                    continue
                seed = seed_for(1103 + index)
                rec = dict(
                    build=BUILD,
                    driver=driver_hash,
                    mode=args.mode,
                    gearSources="ordinary-fields-v2" if args.field_gear_sources else "explicit-role-legacy",
                    level=level,
                    skill=skill,
                    gear=gear,
                    reaction=r,
                    delay=d,
                    party=party,
                    seed=seed,
                )
                if key(rec) in seen:
                    continue
                sid = page.evaluate(
                    "async()=> (await(await fetch('/api/frame',{method:'POST',body:JSON.stringify({steps:0})})).json()).session"
                )
                try:
                    init = setup(sid, case, gear, party, seed, True, legacy_gear=not args.field_gear_sources)
                    data = page.evaluate(
                        driver,
                        dict(
                            **case,
                            skill=skill,
                            gear=gear,
                            party=party,
                            seed=seed,
                            sid=sid,
                            maxTicks=25200,
                            compactFrames=True,
                            readMechanics=True,
                            timingProfile={"reaction": r, "delay": d},
                        ),
                    )
                    for observed in data["responseLog"]:
                        at = observed["deliveredAt"]
                        assert at is None or at == observed["observedAt"] + r + d
                    rec.update(
                        outcome=data["outcome"],
                        ticks=data["elapsedTicks"],
                        simulatedSeconds=data["simulatedSeconds"],
                        deathCause=data["deathCause"],
                        bossHp=data["bossHp"],
                        actorHp=data["actorHp"],
                        phases=data["phases"],
                        firstCastResponses=data["responseLog"],
                        gearLevel=init["itemLevel"],
                        gearRank=init["rarity"],
                        damage=data["outgoing"],
                        damageTaken=data["hurtEvents"],
                    )
                    assert rec["outcome"] in ["win", "loss", "timeout"]
                    with out.open("a", encoding="utf8") as fp:
                        fp.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    seen.add(key(rec))
                    print(
                        len(seen),
                        args.mode,
                        skill,
                        gear,
                        party,
                        r,
                        d,
                        rec["outcome"],
                        rec["ticks"],
                        flush=True,
                    )
                finally:
                    with LOCK:
                        SESSIONS.pop(sid, None)
        finally:
            browser.close()
            server.shutdown()


if __name__ == "__main__":
    main()
