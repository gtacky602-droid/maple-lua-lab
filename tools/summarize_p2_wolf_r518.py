"""Reconcile the charge experiment with the sealed spin-control fights."""
import gzip
import json
from collections import Counter
from pathlib import Path
from summarize_p2_wolf_human_policy import OUT

def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))

def report():
    path = OUT / "dash-display"
    entries = []
    variants = ["r517-control", "shape42", "r518", "r518-walk"]
    for hp in (145700, 90100):
        for index in (1851, 1852):
            name = f"{hp}-regular-r24-l15-s{index}.json.gz"
            sealed = read(OUT / "spin-display/r517" / name)
            for variant in variants:
                row = read(path / variant / name)
                assert row["first"] == sealed["first"] and row["seed"] == sealed["seed"]
                if variant == "r517-control":
                    for key in ("damage", "taken", "milestones", "end", "tick", "party", "bossHP"):
                        assert sealed[key] == row[key], (variant, hp, index, key)
                cues = [e for e in row["cues"] if e["move"] == "WA04"]
                first = cues[0]
                expected = 42 if variant in ("r517-control","shape42") else 24
                assert expected <= first["castTick"] <= expected + 2
                assert all(e["shade"] == ("#74ddff" if variant == "r517-control" else "#aff2ff") and expected <= e["castTick"] <= expected + 2 for e in cues)
                assert all(e["delivered"] == e["seen"] + 39 and e["decided"] == e["seen"] + 24 for e in cues)
                counts = Counter(e["source"] for e in row["taken"])
                entry = dict(variant=variant, index=index, hp=hp, seed=row["seed"], result=row["end"],
                             seconds=row["tick"]/60, bossHP=row["bossHP"], party=row["party"],
                             cause=row["cause"], hits=dict(counts), first=first,
                             beforeFirstActive=84 - (first["castTick"] + 39),
                             chargeCastsObserved=len(cues), damage=row["damage"],
                             chargeHitsByActor=dict(Counter(e["actor"] for e in row["taken"] if e["source"]=="WA04")),
                             raw=f"{variant}/{name}")
                entries.append(entry)
    (path/"comparison.json").write_text(json.dumps(entries,indent=2)+"\n",encoding="utf8")
    lines = ["# 霜路の突進を表示から読むアンドリアス通し戦", "",
             "普通の腕前、反応24コマと追加遅延15コマ、同じ装備と同行者。各行は狼・旅人・北斗の開戦から終端までを実際のWeb版で再生した。原神の実機は未確認。", "",
             "形42はP2の標的固定を42コマに保ち、R518の淡青いカプセルを重ねた。標準24は標的固定も24コマに変更した。着地点は固定時のプレイヤー位置によって変わる。通常の方策は警告を読むと高台へ向かう。端へ歩く方策は見えたカプセルの外側を選び、通常の左右キーで移動する。すべてでWA05はR517の表示。", "",
             "|狼HP|seed通番|突進表示・方策|初観測→入力到着（戦闘コマ）|発動までの余裕|結果|秒|終端の狼HP|突進／回転の被弾回数|",
             "|---:|---:|---|---:|---:|---|---:|---:|---:|"]
    names={"r517-control":"旧床線42","shape42":"カプセル42","r518":"カプセル24","r518-walk":"カプセル24＋端へ歩く"}
    for e in entries:
        c=e["first"]
        result={"win":"勝利","loss":f"全滅 {e['cause']}","censored":"観測打切"}[e["result"]]
        lines.append(f"|{e['hp']:,}|{e['index']}|{names[e['variant']]}|{c['seen']}→{c['delivered']}|{e['beforeFirstActive']}|{result}|{e['seconds']:.2f}|{e['bossHP']:,}|{e['hits'].get('WA04',0)}／{e['hits'].get('WA05',0)}|")
    regular=[e for e in entries if e["variant"]=="r518"]
    walks=[e for e in entries if e["variant"]=="r518-walk"]
    if all(e["hits"].get("WA04",0)==e["hits"].get("WA05",0)==0 and e["cause"]=="WA08" for e in regular):
        lines[2:2]=["固定24で高台へ向かった4戦は、突進と回転の被弾がともに0回になった。全滅は4戦ともWA08。端へ歩く方策での突進被弾は4戦で計"+str(sum(e["hits"].get("WA04",0) for e in walks))+"回だった。",""]
    lines.extend(["", "各HP・各seedで旧床線の全被弾、攻撃別与ダメ、両者と狼の終端HP、経過コマは過去のR517比較と一致。初入力到着時に既に安全な位置にいれば移動キーは変わらない。発動は技84コマで、表の余裕は実際の接触より早いこの基準から測った。総被弾数は生存時間の影響を受ける。", "",
                  "標的固定の時期を変えると着地点・次の行動・生存時間も変わる。2種のseedと固定方策の結果から人の勝率や採用HPを決めるには追加の観測が必要。", "",
                  "[各戦の全ログへのリンクとダメージ集計](comparison.json)・[適用した描画差分](overlay.patch)・[ソースのハッシュ](overlay-source.json)。"])
    lines.extend(["","対照の検出条件も検査した。旧床線を10本以上に限ると短い予告を取りこぼし、予備4戦はすべて71.1秒で全滅した。表の対照では従来どおり床線1本から観測し、R517の保存済み全被弾と照合した。予備試験は `r517/`、本対照は `r517-control/`。","", "再現は `python tools/p2_wolf_human_trials.py --dash-display r518 --hp 145700 --style regular --reaction 24 --lag 15 --indices 1851 1852`。表示に `r517`、`shape42`、`r518`、`r518-walk` を順に使い、HP90,100でも同じ2種を測る。`python tools/summarize_p2_wolf_r518.py` で全被弾、与ダメ、予告色、観測・到着時刻を再照合する。"])
    (path/"README.md").write_text("\n".join(lines)+"\n",encoding="utf8")

if __name__=="__main__":
    report()
