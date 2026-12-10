"""Render the paired replay results and move-exposure table from the checked summaries."""

import argparse
import json
from pathlib import Path

BOSSES = {
    "boss-29010101": ("トワリン", ("WD03",)),
    "boss-29040101": ("若陀龍王", ("WZ12",)),
    "boss-29091001": (
        "召使",
        tuple(f"WK{i:02}" for i in range(1, 19) if i not in (8, 9)),
    ),
    "boss-29150101": ("異端者", ("WH02", "WH03", "WH07", "WH09")),
    "original-tide-surveyor": ("測潮機関士", ("TS06",)),
    "boss-29070101": ("正機の神", tuple(f"WN{i:02}" for i in range(1, 18))),
    "boss-29060201": ("禍津御建鳴神命", ("WR05", "WR10", "WR11", "WR12", "WR13")),
    "boss-29050101": ("淑女", ("WS08", "cocoon")),
    "boss-29122000": ("駒王", ("WT01",)),
    "rerir": ("レリル", ("RR01", "RR03", "RR06", "RR08", "RR09", "RR10", "RR13")),
    "beidou": ("北斗", ("quiet", "baited", "wake", "overhead", "sweep")),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    out = parser.parse_args().out
    bosses = json.loads((out / "bosses.json").read_text(encoding="utf8"))
    lines = [
        "# 同一入力による週ボス・幽境の戦闘比較",
        "",
        "各組は同じ装備・同行・シードで開始した。時間は両版で勝利した組ごとの終了時刻差。",
        "",
        "| 相手 | 組数 | 勝数 R473→R496 | 勝敗が逆転（勝に／敗に） | 勝利時間の差・中央値 [最小, 最大] 秒 | 被弾回数 R473→R496 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    exposures = []
    changes = {}
    for key, result in bosses.items():
        name, targets = BOSSES[key.split("/")[1]]
        old, new, pair = (result[k] for k in ("before", "after", "paired"))

        def hits(stage):
            return sum(v["hits"] for v in stage["incoming"].values())

        lines.append(
            f"| {name} | {old['n']} | {old['outcomes'].get('win', 0)}→{new['outcomes'].get('win', 0)} | {pair['gainedWins']}／{pair['lostWins']} | {pair['winningTimeDeltaMedianSeconds']} {pair['winningTimeDeltaRangeSeconds']} | {hits(old)}→{hits(new)} |"
        )

        def count(stage, target):
            return (
                stage["observedBossMoves"]
                .get(target, {})
                .get("sampledFights", stage["observedPhaseFights"].get(target, 0))
            )

        exposures.append(
            "| "
            + name
            + " | "
            + "、".join(f"{t} {count(old, t)}→{count(new, t)}" for t in targets)
            + " |"
        )
        changes[key] = {}
        for group, fields in (
            ("skills", ("damage", "hits", "dps")),
            ("incoming", ("damage", "hits")),
        ):
            left, right = old[group], new[group]
            changes[key][group] = {
                k: {
                    m: round(right.get(k, {}).get(m, 0) - left.get(k, {}).get(m, 0), 3)
                    for m in fields
                }
                for k in sorted(left.keys() | right.keys())
            }
        changes[key]["deaths"] = [old["deathEvidence"], new["deathEvidence"]]
    lines.extend(
        [
            "",
            "## 調整した技が観測された戦闘数",
            "",
            "数値は R473→R496。1戦に複数の技が出る。記録は6ゲームコマごとで、技の分岐や技の合間の短い予兆には個別の識別子が出ないことがある。",
            "",
            "| 相手 | 主な対象技またはフェーズと観測戦数 |",
            "|---|---|",
            *exposures,
            "",
        ]
    )
    cells = json.loads((out / "cells.json").read_text(encoding="utf8"))
    lines.extend(
        [
            "## 勝率・討伐時間の目標に入った条件",
            "",
            "| 勝率の判定 | 条件数 | R473 | R496 | R496の勝利時間中央値の範囲 |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for kind, skill, title, low, high in (
        ("weekly", "regular", "週ボス・普通（40〜60%）", 0.40, 0.60),
        ("weekly", "expert", "週ボス・上級（85%以上）", 0.85, 1.00),
        ("stygian", "expert", "幽境・上級（20〜40%）", 0.20, 0.40),
    ):
        group = [
            v
            for k, v in cells.items()
            if k.split("/")[0] == kind and k.split("/")[2] == skill
        ]
        if not group:
            continue
        rates = [
            sum(low <= v[stage]["winRate"] <= high for v in group)
            for stage in ("before", "after")
        ]
        times = [
            v["after"]["winMedianSeconds"]
            for v in group
            if v["after"]["winMedianSeconds"] is not None
        ]
        lines.append(
            f"| {title} | {len(group)} | {rates[0]} | {rates[1]} | {min(times):g}〜{max(times):g}秒 |"
        )
    weekly = [v for k, v in cells.items() if k.startswith("weekly/")]
    schedules = [
        sum(
            180 <= v[stage]["winMedianSeconds"] <= 360
            for v in weekly
            if v[stage]["winMedianSeconds"] is not None
        )
        for stage in ("before", "after")
    ]
    lines.extend(
        [
            "",
            f"週ボスで勝利時間中央値が3〜6分に入った条件はR473で{schedules[0]}/{len(weekly)}、R496で{schedules[1]}/{len(weekly)}。",
            "",
        ]
    )
    (out / "RESULTS.md").write_text("\n".join(lines), encoding="utf8")
    (out / "changes.json").write_text(
        json.dumps(changes, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
