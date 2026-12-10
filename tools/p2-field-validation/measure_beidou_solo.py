"""Run the established 37dd35fd wait-walk Chromium controller with no living companion."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

CONTROLLER = "25f9282d"
FILES = [
    "measure_p2_boss_web.py",
    "measure_web_boss_combat.py",
    "p2_beidou_probe.js",
    "web_boss_driver.js",
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--dom", action="store_true")
    parser.add_argument("--seeds", type=int, default=5)
    parser.add_argument("--seed-start", type=int, default=0)
    args = parser.parse_args()
    here = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tools = Path(tmp) / "tools"
        tools.mkdir()
        for f in FILES:
            raw = subprocess.check_output(
                ["git", "show", f"{CONTROLLER}:tools/{f}"], cwd=here
            )
            (tools / f).write_bytes(raw)
        runner = tools / FILES[0]
        code = runner.read_text(encoding="utf8")

        def change(old, new):
            nonlocal code
            assert code.count(old) == 1, old
            code = code.replace(old, new)

        # Retain identical gear and recruitment. Apply the benchmark solo convention
        # before the normal arena entry; the shipped entry must preserve the actor HP.
        change(
            '        core.action(s, "stygian_start:beidou:hard:troupe")',
            '        s.actors[2].hp=0\n        core.action(s, "stygian_start:beidou:hard:troupe")\n        assert s.active==1 and s.actors[2].hp==0',
        )
        change('party=case["ally"],', 'party="solo",')
        change(
            '"bossHp": boss_hp,',
            '"bossHp": boss_hp,\n        "openingPartyHP":[s.actors[1].hp,s.actors[2].hp],',
        )
        if args.dom:
            bridge = (Path(__file__).with_name("browser_key_frames.js")).read_text(
                encoding="utf8"
            )
            change(
                "window.requestAnimationFrame = () => 0",
                "window.requestAnimationFrame = cb => (window.qaNextTick=cb)",
            )
            change(
                "page.wait_for_timeout(450)",
                "page.wait_for_timeout(450)\n                page.evaluate("
                + repr(bridge)
                + ")",
            )
            change(
                "opts = dict(",
                "script=script.replace("
                + repr('const r = await fetch("/api/frame"')
                + ","
                + repr('const r = await window.qaKeyFrame("/api/frame"')
                + ")\n                    opts = dict(",
            )
        runner.write_text(code, encoding="utf8")
        subprocess.run(
            [
                sys.executable,
                str(runner),
                *(["--with-ui"] if args.dom else []),
                "--game-root",
                str(args.checkout.resolve()),
                "--variant",
                "p2",
                "--boss",
                "beidou-hard",
                "--skill",
                "expert",
                "--beidou-probe",
                "wait-walk",
                "--seeds",
                str(args.seeds),
                "--seed-start",
                str(args.seed_start),
                "--out",
                str(args.out.resolve()),
            ],
            check=True,
            cwd=here,
        )


if __name__ == "__main__":
    main()
