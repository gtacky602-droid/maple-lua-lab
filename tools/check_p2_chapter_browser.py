"""Drive the P2 test server from a headless Chrome tab through normal frame requests."""

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright


def verify_receipt(r, expected_hp=86600):
    assert r["done"] and (r["entry"]["level"], r["entry"]["maxhp"]) == (16, expected_hp)
    assert r["route"] == ["mond-town", "mond-road", "mond-hill", "mond-watchtower"]
    result = r["result"]
    assert result["returns"] == 0 and result["quest"]["count"] == 1
    assert any(e["kind"] == "kill" and e["target"] == 1 for e in result["events"])


def play(url, saved_file, output, expected_hp=86600):
    output.mkdir(exist_ok=True, parents=True)
    earned = json.loads(saved_file.read_bytes())
    earned["story"]["quests"]["mond-watchtower-clear"] = {
        "status": "active",
        "count": 0,
        "cycles": 0,
    }
    earned["partyCombat"]["traveler"]["hp"] = 268
    earned["partyCombat"]["companion"]["hp"] = 278
    script = (
        Path(__file__)
        .with_name("p2_chapter_browser.js")
        .read_text(encoding="utf-8-sig")
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome", headless=True, args=["--disable-gpu"]
        )
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 920})
            page.add_init_script(
                "window.chapterFixture=" + json.dumps(earned) + ";" + script
            )
            page.goto(url)
            try:
                page.wait_for_function("window.chapterLog?.entry", timeout=180000)
                page.locator("#game,canvas").first.screenshot(
                    path=str(output / "browser-entry.png")
                )
                # The page caps requests at six game ticks; busy machines can
                # take several wall-clock minutes even while HP keeps changing.
                while not page.evaluate("window.chapterLog.done"):
                    game_time = page.evaluate("window.chapterLog.last.t")
                    page.wait_for_function(
                        "t => window.chapterLog.done || window.chapterLog.last.t > t + 2",
                        arg=game_time, polling=400, timeout=60000,
                    )
                page.locator("#game,canvas").first.screenshot(
                    path=str(output / "browser-end.png")
                )
            finally:
                r = page.evaluate("window.chapterLog")
                (output / "browser.json").write_text(
                    json.dumps(r, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
                )
                print(str(r)[-1000:])
            verify_receipt(r, expected_hp)
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("save", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    play(args.url, args.save, args.output)
