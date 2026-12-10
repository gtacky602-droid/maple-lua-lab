"""Write the comparison table and outcome-specific timings from the actual receipts."""

import argparse, json
from pathlib import Path


def wlt(s):
    return f"{s['wins']}/{s['wipes']}/{s['timeouts']}"


def t(v):
    return f"{v:.2f}" if v is not None else "—"


def tim(s):
    return f"{t(s['winSeconds'])} / {t(s['wipeSeconds'])}"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("file", type=Path)
    a = p.parse_args()
    result = json.loads(a.file.read_bytes())
    m = result["matrix"]
    out = [
        "# 北斗ハードの腕前・装備・同行の18条件",
        "",
        "P2候補HP317,300・上限180秒・被弾上限595で検査した。実験の基準はHP500,100。敵HPだけを変更し、技・攻撃力・入力遅延・報酬を維持した。通常WebのLua戦闘にChromeから移動・攻撃・回避の入力を送り、各seedのHPと技・与ダメージを記録した。ゲーム版は `37dd35fd`。早期全滅時は帰還でHPが回復するため、終了後のHP表示と失敗までの被弾イベントを分けている。",
        "",
        "## 各条件3戦の比較",
        "",
        "各行の数字は勝利／全滅／時間切れ。秒数は勝利戦だけの中央値／全滅戦だけの中央値。時間切れは各180秒。— は対象戦なし。3戦での勝率は探索値として扱う。",
        "",
        "| 腕前 | 装備 | ソロ 勝/全滅/時間切れ | ソロ 勝/全滅 秒 | ソロDPS | 綾華 勝/全滅/時間切れ | 綾華 勝/全滅 秒 | 同行DPS |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for sk, sn in [("novice", "初心者"), ("regular", "普通"), ("expert", "上手")]:
        for gear, gn in [("behind", "遅れ"), ("standard", "標準"), ("ahead", "先行")]:
            s, d = [m[f"{sk}-{gear}-{pa}"]["summary"] for pa in ("solo", "duo")]
            out.append(
                f"| {sn} | {gn} | {wlt(s)} | {tim(s)} | {s['dps']:,.1f} | {wlt(d)} | {tim(d)} | {d['dps']:,.1f} |"
            )
    out += [
        "",
        "## 上手・先行装備の追加試行",
        "",
        "HP選定に使った最初の10種と、決定後の評価種を区別した。既存ログの30種中、HP選定に使わなかった20種と、今回初めて使った10種（両編成）を記載。18条件表の同行3種は既存20種の内数で、再加算していない。",
        "",
        "| 範囲 | 勝／全滅／時間切れ | 勝率 | 95% Wilson区間 | 勝利時間の中央値 | 北斗平均残HP |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    cohorts = result["expertDuoCohorts"]
    for name, s in [
        ("同行・HP選定10種", cohorts["hpSelection"]),
        ("同行・選定後の先行20種", cohorts["previouslyUnseen"]),
        ("同行・追加の独立10種", result["independent"]["duo"]["summary"]),
        ("ソロ・同じ独立10種", result["independent"]["solo"]["summary"]),
        ("同行・HP選定後の重複しない30種", cohorts["distinctAfterSelection"]),
    ]:
        lo, hi = s["winWilson95"]
        out.append(
            f"| {name} | {wlt(s)} | {s['winRate']:.0%} | {lo:.1%}〜{hi:.1%} | {t(s['winSeconds'])} | {s['bossHP']:,.0f} |"
        )
    out += [
        "",
        "## 装備と操作条件",
        "",
        "Lv58固定。ソロは綾華の加入・装備を保持したまま、正規開戦の直前に同行HPを0にした試験条件。同行側は両役を満タンで開始。旅人／綾華の攻撃・最大HPは遅れ238/604・178/614、標準302/730・178/614、先行570/992・235/730。P2 Luaで武器と聖遺物を入手・強化・装備し、両役の攻撃、HP、会心率、会心ダメージ加算、通常・技・元素加算の7項目をSolの花修正後 `a4c2b643` と照合した。遅れ／標準の綾華にはゲーム本来の入門の花HP+10があり、比較元 `3f2245b1` の604との差も残した。",
        "",
        "操作方針とseedを採集前のコミット `5f609c14` に固定。初心者は36tickごとに通常攻撃を判断し、ガードや赤枠を読まず、基本の回避抽選は18%。普通は21tickごとに判断し、ガードは待ち、予兆が出て24tick以後に赤枠の外へ移動する（基本回避60%）。上手は12tickごとに判断し、予兆から12tick以後に同じ退避を行う（基本回避92%）。普通・上手は赤枠を処理している間は攻撃を解き、通常の回避抽選よりこの入力を優先する。すべての種は同じ規則で生成した。これらは自動入力の区分で、人間の勝率との対応は未検証。",
        "",
        "[事前計画・seed](plan.json) · [各戦の勝敗・残HP・被弾源・装備照合](results.json) · [戦闘イベントと操作の圧縮記録](web-traces.jsonl.gz)",
        "",
        "再現は `python tools/p2-field-validation/matrix_beidou.py <P2初版ラボ> <3f2245b1のモデル> <出力.gz> <novice|regular|expert> <behind|standard|ahead> <solo|duo>`。上手・先行で追加10種を測る場合は `--independent` を付ける。結果の集計は `summarize_matrix.py <作業フォルダ> <既存hp317300.gz> <a4c2b643のモデル> <出力先>`。",
    ]
    (a.file.parent / "README.md").write_text("\n".join(out) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
