"""Write the end-to-end wolf calibration handoff from saved encounter outcomes."""
import gzip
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
        '開発用1850を下表から外した。未知の1851〜1856は過去29ファイルの64種の戦闘シードとの重複0件。[シードの照合](seed-audit.json)。通常終了前の600秒観測上限を「打切」として記録した。勝利秒は討伐に成功した試行の平均。DPSは移動と演出を含む全経過の実与ダメージ。','',
        '|狼HP|方策|腕前|反応＋遅延（コマ）|勝／敗／打切|勝利秒|経過秒|DPS|高台滞在|最後の被弾|',
        '|---:|---|---|---:|---:|---:|---:|---:|---:|---|']
    for r in rows:
        win='—' if r['meanWinSeconds'] is None else f"{r['meanWinSeconds']:.1f}"
        cell='／'.join(str(r[k]) for k in ('wins','losses','censored'))
        why='、'.join(f'{k}×{v}' for k,v in r['causes'].items()) or '—'
        route='再接近' if r['route']=='return' else '高台維持'
        skill='普通' if r['style']=='regular' else '上手'
        lines.append(f"|{r['bossHp']:,}|{route}|{skill}|{r['reaction']}＋{r['inputLag']}|{cell}|{win}|{r['meanElapsed']:.1f}|{r['meanDps']:.1f}|{r['shareOnUpper']:.1%}|{why}|")
    lines+=['','[開発・未使用の別集計とWilson 95%区間](summary.json)・[試行ごとの入力起点・HP・被弾・与ダメージ](trials/)。シード通番をSHA-256で戦闘乱数に写した。出力する描画命令を絞った計測器は、同一シードのHP・全被弾・行動と戦闘結果が元の計測器と一致した。変換負荷の高い2条件は処理途中で終了し、同一シードで再実行した。完走ログのある分だけを集計した。再生は tools/p2_wolf_human_trials.py の --style、--reaction、--lag、--indices、--hp、--route を表の値に合わせる。原神実機、薬を使う攻略、装備違い、人による勝率は未確認。']
    dev={}
    for path in (OUT/'trials').glob('*s1850*.gz'):
        trial=json.loads(gzip.decompress(path.read_bytes()))
        dev[(trial.get('route','return'),trial['first']['hp'],trial['style'],trial['reaction'],trial['lag'])]=trial
    lines+=['','## 勝敗が分かれた場面','',
        '同じ開発シード1850でHP・入力遅延を固定し、高台を離れる判断だけを変えた比較。与ダメージは旅人と北斗を分け、実際に敵HPから差し引かれた量を記録した。','',
        '|狼HP|腕前・反応＋遅延|高台の扱い|結果・秒|旅人の与ダメ|北斗の与ダメ|被弾回数|終了HP（旅人／北斗）|',
        '|---:|---|---|---|---:|---:|---:|---:|']
    for skill,rx,lag in [('regular',24,15),('expert',15,30)]:
        label='普通' if skill=='regular' else '上手'
        for hp in (145700,90100):
            for route in ('return','retained'):
                trial=dev.get((route,hp,skill,rx,lag))
                if not trial:continue
                amounts=[sum(v for k,v in trial['damage'].items() if k.startswith(str(i)+'/')) for i in (1,2)]
                standing='再接近' if route=='return' else '高台維持'
                outcome={'win':'勝','loss':'敗','censored':'打切'}[trial['end']]
                lines.append(f"|{hp:,}|{label} {rx}＋{lag}|{standing}|{outcome} {trial['tick']/60:.2f}|{amounts[0]:,}|{amounts[1]:,}|{len(trial['taken'])}|{trial['party'][0]}／{trial['party'][1]}|")
    lines+=['','普通24＋15の再接近では、両方のHP設定で開幕から59.4秒までの被弾・与ダメージが同じだった。高台維持ではHP90,100で強制交代を避け、332.4秒で討伐した。上手15＋30では両HPとも4回の被弾で勝ち、HPを下げた分だけ後半の攻撃回数が減った。','',
        '90,100は高台を使う場合の討伐時間を短くする候補として残す。普通の40〜60%と上手85%以上を同時に満たす根拠はまだない。クリティカルなどの戦闘乱数だけを変えた試行では、同じ足場選択と被弾順を繰り返すため、2方策の成績を任意の重みで平均して勝率を作っていない。']
    def retained(hp,style,rx,lag):
        return next((r for r in rows if (r['route'],r['bossHp'],r['style'],r['reaction'],r['inputLag'])==('retained',hp,style,rx,lag)),None)
    old=retained(145700,'regular',24,15)
    new=retained(90100,'regular',24,15)
    expert=retained(145700,'expert',15,30)
    if all((old,new,expert)):
        lines[2:2]=[f"未知シードで高台を維持した普通操作（反応24＋入力15コマ）は、HP145,700で{old['wins']}/{old['n']}勝、平均{old['meanWinSeconds']:.1f}秒。HP90,100では{new['wins']}/{new['n']}勝、平均{new['meanWinSeconds']:.1f}秒。上手操作（15＋30コマ）は元HPで{expert['wins']}/{expert['n']}勝、平均{expert['meanWinSeconds']:.1f}秒だった。",'']
    lines+=['','標準R517ではWA05の範囲を1コマ目から表示し、攻撃判定は84〜107コマのまま。本表はP2の凍結Web実装で収録した。R517の新しい予告での勝率は別途確認する。[標準側の変更 #495](https://github.com/gtacky602-droid/maple-lua-lab/pull/495)']
    (OUT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
if __name__=='__main__':render()
