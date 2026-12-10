"""Write the end-to-end wolf calibration handoff from saved encounter outcomes."""
import json
from pathlib import Path
from summarize_p2_wolf_human_policy import summarize,OUT

def render():
    summarize()
    d=json.loads((OUT/'summary.json').read_bytes())
    model=json.loads((OUT/'model-inputs.json').read_bytes())
    rows=[r for r in d['rows'] if r['cohort']=='holdout']
    lines=['# アンドリアスの予兆・立ち位置・HPを比べた実戦試験','',
        'Lv24の狼に旅人と北斗で入場し、ヘッドレスChromeから通常のWeb版へ入力した。旅人は港の護送剣+5、攻撃126・HP369、北斗は攻撃75・HP342。基準はP2の敵HP145,700、威力倍率3.4、単発上限166。比較の90,100はSolのP1と同じHPを使い、威力はP2に固定した。薬・復活・戦闘中のパラメータ変更は使っていない。','',
        '## 元モデルと公開画面の違い','',
        'Solの同条件1,000戦では普通51.4%・勝利時平均292.24秒、上手99.6%・268.52秒。反応の中央値は普通0.35秒／上手0.20秒で、見落とし10%／3%、操作のばらつきも含む。今回の実測は固定反応0.25秒／0.40秒と固定入力遅延を比較した。ゲーム側の乱数はシードごとに独立で、判断を乱数で故意に失敗させる処理は加えていない。[Solの選択条件・入力値](model-inputs.json)','',
        '従来の高台方策は、開幕から足場中央へ歩きながらジャンプする。新方策は床に実際に出た点線・波・氷雨の点から避難判断を始める。状態に入る前の敵の予定着地点を変えても入力は同一で、予兆を消した対照では避難ジャンプ0回。床線を30コマで初表示する検査では初回のジャンプが45〜84コマに届き、6通りすべてで指定の反応と遅延に一致した。[6通りの陰性対照](cue-transport.json)','',
        '「再接近」は床線が消えたら通常攻撃距離へ戻る。上手設定では届く範囲で足場に留まり、送信済みの歩行入力を見越して方向を切り替える。「高台維持」は初めて床線を見て反応した後、その足場を使い続け、氷雨の印で位置を変える。初撃前に高台へ先回りする設定は含めていない。','',
        '## 未使用シードの結果','',
        '開発用1850を下表から外した。通常終了前の600秒観測上限を「打切」として記録した。勝利秒は討伐に成功した試行の平均。DPSは移動と演出を含む全経過の実与ダメージ。','',
        '|狼HP|方策|腕前|反応＋遅延（コマ）|勝／敗／打切|勝利秒|経過秒|DPS|高台滞在|最後の被弾|',
        '|---:|---|---|---:|---:|---:|---:|---:|---:|---|']
    for r in rows:
        win='—' if r['meanWinSeconds'] is None else f"{r['meanWinSeconds']:.1f}"
        cell='／'.join(str(r[k]) for k in ('wins','losses','censored'))
        why='、'.join(f'{k}×{v}' for k,v in r['causes'].items()) or '—'
        route='再接近' if r['route']=='return' else '高台維持'
        skill='普通' if r['style']=='regular' else '上手'
        lines.append(f"|{r['bossHp']:,}|{route}|{skill}|{r['reaction']}＋{r['inputLag']}|{cell}|{win}|{r['meanElapsed']:.1f}|{r['meanDps']:.1f}|{r['shareOnUpper']:.1%}|{why}|")
    lines+=['','[開発・未使用の別集計とWilson 95%区間](summary.json)・[試行ごとの入力起点・HP・被弾・与ダメージ](trials/)。シード通番をSHA-256で戦闘乱数に写した。再生は tools/p2_wolf_human_trials.py の --style、--reaction、--lag、--indices、--hp、--route を表の値に合わせる。原神実機、薬を使う攻略、装備違い、人による勝率は未確認。']
    (OUT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
if __name__=='__main__':render()
