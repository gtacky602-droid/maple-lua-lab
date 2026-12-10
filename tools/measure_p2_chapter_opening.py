"""Observe the first 45 seconds without changing the paired run's inputs."""

import argparse
import json
import sys
from pathlib import Path

from measure_p2_chapter import PRESETS, SEEDS, trial, write


class Opening:
    def __init__(self):
        self.windows = []
        self.ko_tick = [None, None]

    def before(self, tick, s, boss):
        if tick % 300 == 0:
            self.row = {
                "startTick": tick,
                "endTick": tick,
                "bossHpStart": boss.hp,
                "dealtToChief": [0, 0],
                "actualHpLost": [0, 0],
                "aliveTicks": [0, 0],
                "hpEnd": [0, 0],
            }
            self.windows.append(self.row)
        for i in (0, 1):
            if s.actors[i + 1].hp > 0:
                self.row["aliveTicks"][i] += 1
        self.boss_hp = boss.hp

    def after(self, tick, s, boss, events):
        r = self.row
        credited = 0
        for ev in events:
            if ev.kind == "hit" and ev.target == boss.id:
                r["dealtToChief"][ev.actor - 1] += ev.value
                credited += ev.value
        assert self.boss_hp - boss.hp == credited
        meter = s.p2OpeningHp
        for i in (0, 1):
            loss = meter.loss[i + 1]
            r["actualHpLost"][i] += loss
            meter.loss[i + 1] = 0
            if meter.ko[i + 1] and self.ko_tick[i] is None:
                self.ko_tick[i] = tick + 1
            r["hpEnd"][i] = 0 if self.ko_tick[i] is not None else s.actors[i + 1].hp
        r["bossHpEnd"] = boss.hp
        r["endTick"] = tick + 1
        r["aliveSeconds"] = [round(t / 60, 4) for t in r["aliveTicks"]]
        r["observedSeconds"] = round((r["endTick"] - r["startTick"]) / 60, 4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("experiment", type=Path)
    ap.add_argument("evidence", type=Path)
    a = ap.parse_args()
    sys.path.insert(0, str(a.experiment.resolve()))
    from runtime import native, runtime

    src = a.evidence
    baseline = json.loads((src / "web-controls.json").read_bytes())
    earned = json.loads((src / "earned-lv16.json").read_bytes())
    lua, core = runtime(p2_trial=True)
    lua.execute(
        Path(__file__)
        .with_name("observe_chapter_contact.lua")
        .read_text(encoding="utf-8-sig")
    )(core)
    lua.execute("""return function(C)
      local previous=C.damageActor
      C.damageActor=function(s,a,...)
        local before=a.hp
        local result=previous(s,a,...)
        local meter=s.p2OpeningHp
        if meter and before>a.hp then
          meter.loss[a.id]=meter.loss[a.id]+before-a.hp
          if a.hp==0 then meter.ko[a.id]=true end
        end
        return result
      end
    end""")(core)
    rows = []
    for i, seed in enumerate(SEEDS):
        for skill in PRESETS:
            for position in ("close", "floor720"):
                observer = Opening()
                result = trial(
                    core, lua, earned, seed, 4, "duo", skill, native, position, observer
                )
                assert result in baseline["rows"], (seed, skill, position)
                rows.append(
                    {
                        "seed": seed,
                        "split": "fit" if i < 3 else "heldOut",
                        "skill": skill,
                        "position": position,
                        "encounterEnd": result["result"],
                        "encounterSeconds": result["seconds"],
                        "knockoutTickInOpening": observer.ko_tick,
                        "windows": observer.windows,
                    }
                )
        write(
            src / "opening-45s.json",
            {
                "tickRate": 60,
                "clock": "entered mond-watchtower, before movement",
                "setup": "+4 SW01, Amber AI, no potions",
                "fullFightMatchesOriginal": len(rows),
                "rows": rows,
            },
        )
        print(seed, len(rows), flush=True)


if __name__ == "__main__":
    main()
