"""Read completed Web trials and retain each policy and party loadout separately."""
import collections
import json
from pathlib import Path
import statistics

from summarize_web_boss_combat import wilson

BASE = Path(__file__).resolve().parents[1] / "evidence"
OUT = BASE / "web-boss-calibration"


def read(path, boss):
    if not path.exists():
        return []
    result=[]
    for line in path.read_text(encoding="utf8").splitlines(keepends=True):
        if line.endswith("\n"):
            row=json.loads(line)
            if row["bossId"]==boss:
                result.append(row)
    return result


def describe(rows):
    seen=set()
    for row in rows:
        assert row["seed"] not in seen, "Duplicate seed in a calibration cell"
        seen.add(row["seed"])
    outcomes=collections.Counter(r["outcome"] for r in rows)
    wins=outcomes["win"]
    resolved=wins+outcomes["loss"]
    times=[r["simulatedSeconds"] for r in rows if r["outcome"]=="win"]
    return dict(n=len(rows),seeds=sorted(seen),outcomes=dict(outcomes),resolved=resolved,wins=wins,
        winRate=wins/resolved if resolved else None,wilson95=wilson(wins,resolved),
        medianWinSeconds=round(statistics.median(times),3) if times else None)


def main():
    data=json.loads((BASE/"web-boss-combat/scope.json").read_text(encoding="utf8"))
    results=[]
    for boss in dict.fromkeys(r["bossId"] for r in data if r["kind"]=="stygian"):
        baseline = BASE/"web-boss-combat/stygian-expert/attempts.ndjson"
        if boss=="rerir":
            baseline=OUT/"stygian-fog-aid/attempts.ndjson"
        if boss=="ronova":
            baseline=OUT/"ronova-verdict/attempts.ndjson"
        for party,source in (("solo",baseline),("joined-amber",baseline),("equipped-amber",OUT/("ronova-verdict-equipped" if boss=="ronova" else "equipped-amber")/"attempts.ndjson")):
            rows=[r for r in read(source,boss) if r["party"]==("solo" if party=="solo" else "amber")]
            results.append(dict(kind="stygian",bossId=boss,level=next(r["level"] for r in data if r["bossId"]==boss),
                skill="expert",gear="advanced",party=party,source=source.relative_to(BASE).as_posix(),**describe(rows)))
    for boss in dict.fromkeys(r["bossId"] for r in data if r["kind"]=="weekly"):
        source=OUT/("loom-shuttles" if boss=="original-twin-shuttle-loom" else "weekly-repeats")/"attempts.ndjson"
        for skill in ("regular","expert"):
            for party in ("solo","amber"):
                rows=[r for r in read(source,boss) if r["party"]==party and r["skill"]==skill]
                results.append(dict(kind="weekly",bossId=boss,skill=skill,gear="current",party=party,
                    level=next(r["level"] for r in data if r["bossId"]==boss),
                    source=source.relative_to(BASE).as_posix(),**describe(rows)))
    (OUT/"target-bands.json").write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    table=["# 目標帯と照合するWeb試行","",
        "同じ装備段階で、極限では上級＋先行装備、週ボスでは普通／上級＋現行装備の操作を繰り返した。表の分子は勝利、分母は勝敗が確定した試行数。勝利があるセルでは勝利時間の中央値を秒で併記した。打ち切りは分母から外し、「保留」で示す。","","| 極限ボス | Lv | ソロ | 加入時アンバー | 同段階装備アンバー |","| --- | ---: | --- | --- | --- |"]
    def fmt(r):
        if not r["n"]:
            return "未測定"
        text=f"{r['wins']}/{r['resolved']}"
        if r["wins"]:
            text+=f"、{r['medianWinSeconds']:.1f}秒"
        if r["n"]>r["resolved"]:
            text+=f"、保留{r['n']-r['resolved']}"
        return text
    for boss in dict.fromkeys(r["bossId"] for r in results if r["kind"]=="stygian"):
        rows=[r for r in results if r["bossId"]==boss]
        table.append("| "+" | ".join([boss,str(rows[0]["level"]),*[fmt(r) for r in rows]])+" |")
    table+=["","| 週ボスID | Lv | 普通ソロ | 普通＋アンバー | 上級ソロ | 上級＋アンバー |",
            "| --- | ---: | --- | --- | --- | --- |"]
    for boss in dict.fromkeys(r["bossId"] for r in results if r["kind"]=="weekly"):
        rows=[r for r in results if r["bossId"]==boss]
        table.append("| "+" | ".join([boss,str(rows[0]["level"]),*[fmt(r) for r in rows]])+" |")
    table+=["","[各セルのシード、95％ Wilson 区間、試行元ファイル](target-bands.json) を同時に保存した。人間のプレイ時間・勝率は実測していない。","",
        "レリルは灯火、ロノヴァはRN05の列、RN06・RN08の地上影と門を処理する操作を使用。初期版のギミック入力漏れによる打ち切りや裁定失敗は、ここでのバランス比較から除外している。",""]
    (OUT/"RESULTS.md").write_text("\n".join(table),encoding="utf8")
    print(sum(r["n"] for r in results),"target-band attempts")

if __name__=="__main__":
    main()
