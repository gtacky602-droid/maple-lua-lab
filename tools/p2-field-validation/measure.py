"""Run a private P2 lab server and drive its real app.js input events in headless Chromium."""

import argparse
import functools
import gzip
import json
import math
import random
import sys
import threading
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
SITES = {13: "sites-hunt-7092", 38: "sites-hunt-7218"}
SKILLS = {13: ["SK02", "SK01"], 38: ["SK29", "SK07", "SK02", "SK05"]}
RANGES = {13: [380, 170], 38: [360, 160, 380, 180]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("p2_checkout", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--policy", choices=["pursuit", "average"], default="average")
    p.add_argument(
        "--upper",
        action="store_true",
        help="Pursue the original first-platform spawn and probe from below",
    )
    p.add_argument(
        "--amber",
        choices=["attack", "hold"],
        help="Run with a living Amber and use the ally-fire menu",
    )
    p.add_argument("--seeds", type=int, default=30)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--levels", type=int, nargs="+", default=[13, 38])
    args = p.parse_args()
    sys.path.insert(0, str(args.p2_checkout.resolve()))
    import server
    from runtime import runtime, native
    from experience import LEVELS

    server.runtime = functools.partial(runtime, p2_trial=True)
    samples = {}

    class Handler(server.Handler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            if self.path != "/qa":
                return super().do_POST()
            try:
                req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                sid = req["session"]
                with server.LOCK:
                    if req["op"] == "start":
                        env = server.SESSIONS[sid]
                        lv = req["level"]
                        seed = req["seed"]
                        vm, c = server.runtime()
                        s, snap, finish = vm.execute(
                            (HERE / "fixture.lua").read_bytes()
                        )(
                            c,
                            lv,
                            SITES[lv],
                            seed,
                            LEVELS[lv - 1]["maple_reference_total_exp_to_reach"],
                            vm.table_from(SKILLS[lv]),
                            args.upper,
                        )
                        if args.amber:
                            assert lv == 38 and not args.upper
                            finish = vm.execute((HERE / "reaction.lua").read_bytes())(
                                c, s, finish
                            )
                        env.update(lua=vm, core=c, state=s)
                        samples[sid] = snap, finish
                    out = samples[sid][1 if req["op"] == "end" else 0]()
                self.send_json(200, native(out))
            except Exception as ex:
                self.send_json(500, {"error": repr(ex)})

    args.out.mkdir(parents=True, exist_ok=True)
    with (
        tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp,
        sync_playwright() as pw,
    ):
        lab = server.LabServer(
            ("127.0.0.1", 0),
            Handler,
            daily_path=Path(tmp) / "daily.sqlite",
            ranking_path=Path(tmp) / "rank.sqlite",
        )
        lab.comparison_mode = True
        th = threading.Thread(target=lab.serve_forever, daemon=True)
        th.start()
        with pw.chromium.launch(channel="chrome", headless=True) as browser:
            page = browser.new_page(viewport={"width": 1100, "height": 800})
            page.set_default_timeout(30000)
            page.add_init_script(
                """window.qaRaf=[];window.qaNow=performance.now();window.requestAnimationFrame=fn=>{qaRaf.push(fn);return qaRaf.length};window.qaFrame=async()=>{let fs=qaRaf.splice(0);qaNow+=100;for(const fn of fs)await fn(qaNow)}"""
            )
            page.goto(f"http://127.0.0.1:{lab.server_port}/")
            page.wait_for_function("window.qaRaf.length>0", polling=50)
            for _ in range(120):
                page.evaluate("qaFrame()")
                if page.evaluate("Boolean(window.lab?.frame?.session)"):
                    break
                page.wait_for_timeout(100)
            sid = page.evaluate("window.lab.frame.session")

            def qa(op, **vals):
                res = page.request.post(
                    f"http://127.0.0.1:{lab.server_port}/qa",
                    data=dict(op=op, session=sid, **vals),
                )
                assert res.ok, res.text()
                return res.json()

            for lv in args.levels:
                for n in range(args.start, args.start + args.seeds):
                    seed = 20261210 + n
                    file = args.out / f"L{lv}-s{seed}.json.gz"
                    if file.exists():
                        continue
                    s = qa("start", level=lv, seed=seed)
                    if args.amber == "hold":
                        page.locator("#allyFire").click()
                        page.locator("h1").first.click()
                    rng = random.Random(seed)
                    held = set()
                    decide = 0
                    skill_at = 0
                    delay = 0
                    reaction = None
                    telegraph = False
                    recovery = 0
                    prev_lock = 0
                    evades = 0
                    opened_with_wind = False
                    captures = set()
                    probe_at = None
                    for batch in range(550):
                        if s["dead"] or s["down"] or s["tick"] >= 2700:
                            break
                        dx = s["ex"] - s["x"]
                        dy = s["ey"] - s["y"]
                        direction = 1 if dx > 0 else -1
                        if prev_lock > 0 and s["lock"] <= 0:
                            recovery = s["tick"] + 9
                        prev_lock = s["lock"]
                        if (
                            args.policy == "average"
                            and s["warning"] > 0
                            and not telegraph
                        ):
                            reaction = (
                                None
                                if rng.random() < 0.10
                                else s["tick"]
                                + round(21 * math.exp(rng.gauss(0, 0.25)))
                            )
                        telegraph = s["warning"] > 0
                        target = set(held)
                        if s["tick"] >= decide:
                            decide = s["tick"] + 21
                            target = set()
                            if abs(dx) > 70 or s["dir"] != direction and abs(dx) > 4:
                                target.add("ArrowRight" if dx > 0 else "ArrowLeft")
                            if dy < -42:
                                target.add("Space")
                            if dy > 40:
                                target.add("ArrowDown")
                            delay = args.policy == "pursuit" and rng.random() < 0.15
                        if abs(dx) <= 70 and s["dir"] == direction:
                            target.difference_update({"ArrowRight", "ArrowLeft"})
                        if args.policy == "average":
                            delay = s["tick"] < recovery
                        if telegraph and reaction is not None and s["tick"] >= reaction:
                            page.keyboard.press("Shift")
                            reaction = None
                            evades += 1
                        target.discard("j")
                        intended = None
                        if s["tick"] >= skill_at and not delay and not s["lock"] > 0:
                            for j, key in enumerate(SKILLS[lv]):
                                if (
                                    args.policy == "average"
                                    and s["ehp"] <= (120 if lv == 13 else 396)
                                    and s["ncd"] <= 0
                                    and abs(dx) <= 125
                                ):
                                    break
                                if (
                                    s["cd"][j] <= 0
                                    and abs(dx) <= RANGES[lv][j]
                                    and (s["dir"] == direction or key == "SK29")
                                ):
                                    intended = j
                                    break
                        if args.upper and (
                            not s["landed"] or s["tick"] < s["landed"] + 42
                        ):
                            intended = None
                        if args.amber and not opened_with_wind:
                            intended = None
                            delay = True
                            if s["tick"] >= 90:
                                page.keyboard.press("k")
                                opened_with_wind = True
                        if intended is not None:
                            page.keyboard.press(str(intended + 1))
                            skill_at = s["tick"] + 6
                        elif not delay and abs(dx) < 125 and abs(dy) < 85:
                            target.add("j")
                        if args.upper and (
                            probe_at is None or s["tick"] < probe_at + 42
                        ):
                            # Match horizontal distance before a ground-only normal attack.
                            # Forgo macros while approaching and allow both pulses to finish.
                            intended = None
                            target = set()
                            if abs(dx) > 55 or (s["dir"] != direction and abs(dx) > 5):
                                target.add("ArrowRight" if dx > 0 else "ArrowLeft")
                            elif probe_at is None:
                                probe_at = s["tick"]
                            if probe_at is not None and s["tick"] - probe_at < 6:
                                target.add("j")
                        elif args.upper and s["y"] > s["ey"] + 50 and s["ground"]:
                            if "Space" in held:
                                page.keyboard.up("Space")
                                held.discard("Space")
                            target.add("Space")
                        if (
                            args.upper
                            and probe_at is not None
                            and s["tick"] >= probe_at + 42
                        ):
                            if not s["landed"]:
                                target.discard("j")
                            elif s["tick"] < s["landed"] + 42:
                                if abs(dx) <= 125 and s["dir"] == direction:
                                    target.add("j")
                        for key in held - target:
                            page.keyboard.up(key)
                        for key in target - held:
                            page.keyboard.down(key)
                        held = target
                        page.evaluate("qaFrame()")
                        s = qa("state")
                        if args.upper and n == args.start:
                            phases = {
                                "ground": probe_at is not None
                                and s["tick"] >= probe_at + 12,
                                "jump": s["y"] < s["ey"] - 15 and not s["ground"],
                                "landed": s["landed"] > 0,
                            }
                            for phase, ready in phases.items():
                                if ready and phase not in captures:
                                    page.screenshot(
                                        path=args.out / f"L{lv}-{phase}.png"
                                    )
                                    captures.add(phase)
                    result = qa("end")
                    for key in held:
                        page.keyboard.up(key)
                    result["stop"] = (
                        "kill"
                        if result.get("kill")
                        else "down"
                        if result.get("down")
                        else "timeout"
                    )
                    result["groundProbeAt"] = probe_at
                    result["policy"] = args.policy
                    result["dodgeInputs"] = evades
                    result["driver"] = (
                        "Playwright keydown/up, app.js requestAnimationFrame, six shipping ticks per response"
                    )
                    file.write_bytes(
                        gzip.compress(
                            json.dumps(result, separators=(",", ":")).encode(), mtime=0
                        )
                    )
                    if n == args.start:
                        page.screenshot(path=args.out / f"L{lv}-first.png")
                        print(
                            lv,
                            seed,
                            result["stop"],
                            result["elapsed"],
                            result.get("firstHit"),
                            flush=True,
                        )
        lab.shutdown()
        lab.server_close()


if __name__ == "__main__":
    main()

