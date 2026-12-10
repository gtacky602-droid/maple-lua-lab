# 週ボス・幽境のWeb戦闘計測

[ボス別の勝率・討伐時間の表](RESULTS.md)と[同じ集計のJSON](target-bands.json)には、週ボス16体の普通／上級・現行装備と、幽境7体の上級・先行装備を収録した。[全414条件](matrix.json)ではシード別の試行数、勝利・敗北・時間切れ、勝利時と敗北時それぞれの戦闘秒中央値を確認できる。[全試行の終了ティックとHP](trial-index.json)から個別の結果を追える。

## 戦闘条件

以下の2,070戦は、通常敵の明示的な役割タグから装備の入手先を選んだ初回計測。推奨Lv20〜32の週ボス5体では3段階すべてにLv34の狩場が選ばれていた。修正後は、挑戦レベルで通れる狩場をゲームのゲート判定で選ぶ。[装備の入手先と2体の再測定](GEAR_SOURCES.md)

- ヘッドレスChromeでローカルのラボを開き、Web画面と同じフレームAPIで6ティックずつ進めた。60ティックをゲーム内の1秒とする。開始時に必要なレベル、装備、加入状況、会場を設定し、開始以降は移動・回避・通常攻撃・技・ギミック操作だけを送る。23会場とも開幕の画面を撮影し、[会場・モード・推奨レベル](admission-levels.json)を照合した。
- 週ボスは標準、幽境は各ボスの「極限」。幽境のセットは全て troupe。ソロは旅人のみ。同行時は旅人とアンバー。両者に同じ装備段階の強化0の聖遺物を5枠装着した。通常敵のドロップ元を、推奨レベルより30／20／10低い値に最も近い狩場から選ぶ。その狩場のドロップ規則にあるレア度の下限／中央／上限を「早期／現行／先行」とした。装備を拾うまでの時間は戦闘時間に含めていない。
- 初心者／普通／上級の入力判断は36／18／6ティックおき。視認できた危険に回避行動を選ぶ確率は18／60／92%。初心者は通常攻撃、普通・上級は近距離で習得済みかつ発動可能な技をゲームの通常アクションで試す。全段階が防衛対象、灯火、影・門などの攻略条件を知っている。探索して手順を学ぶ時間は含まない。この操作方策とシードでの成績であり、人間の勝率は未測定。
- 1戦420秒を上限とした。各条件5戦なので、5勝／5戦でもWilson 95%区間は56.6〜100%。時間切れを敗北と区別し、勝率の分母は勝敗確定数とした。帰還時はHPが復元されるため、[確定した敗北と最後に観測した被弾](unresolved-and-loss.json)を分けた。[51敗の同一シード再試行](loss-replays.json)では、全件で終了時刻とHP・与ダメが一致し、最後の被弾技または環境要因を特定できた。アペプでは心の防衛失敗も敗北に含む。
- [ボス別DPSと被弾数](damage-by-move.json)、[414条件別の技・命中・DPS](cell-damage.json)、[発動者と技の日本語名](player-moves.json)を収録した。与ダメは実際の命中イベントの技キー・発動者・標的別。DPSの分母はボスごとの総戦闘時間。被弾の「観測区間」は画面の技表示が切り替わるまでの時間で、持続する床・環境ダメージが混じる。[個々の被弾原因を検証した46戦](incoming-provenance.json)では291件すべてについて発生元を特定した。淑女の氷繭中29件のうち19件は極寒、10件は繭の直接攻撃。正機の神の被弾11件のうち6件は属性床。

## 個別の比較

- [幽境・上級＋先行装備](extreme-independent.json)では7体ともソロ20勝／20戦、同行20勝／20戦。計280戦は独立系列のシードで実行した。各20戦のWilson 95%区間下限は83.9%。現条件では目標の20〜40%を上回った。
- [極限の開幕装備・実ダメージ](extreme-loadouts.json)では、シード1103の北斗戦は旅人ATK29,805、北斗HP2,860で、技2の1命中で決着した。固定時間のあるフェーズはHPと別に検証する。
- [淑女の氷繭](signora-moths.json)では、同じ初心者操作・同じ装備で、紅蓮蛾を四度拾って繭のそばで攻撃する経路だけを変えた。対照はソロ3敗、同行3件が時間切れ。経路を追加すると6勝／6戦で、討伐は14.3〜36.1秒。元の414条件にこの再試行は混ぜていない。
- [淑女の氷繭を18条件で再試行](signora-moth-matrix.json)した。R467のWeb版で腕前3段階・装備3段階・ソロ／アンバー同行を組み合わせ、各条件で同じ5シードを使った。蛾を取りに行く経路を入れると、90戦の結果は60勝・15敗・時間切れ15件から、84勝・6敗・時間切れ0件になった。対照90戦の勝敗・終了ティック・最終HPは元の計測と全件一致。どちらの経路でも勝った60組の討伐は中央値で57.6秒短縮した。残った6敗は初心者ソロのシード1106・1107が装備3段階で各2敗し、最後の被弾はいずれも炎の温度ダメージだった。普通・現行装備はソロ、同行とも5勝／5戦。討伐時間中央値は15.2秒と13.1秒で、現行の自動入力では週ボスの目標3〜6分を下回る。この比較は元の2,070戦とは別に集計した。
- [ロノヴァの入力遅延](ronova-latency.json)は、左・中央・右の3開始位置、15〜24ティックの反応時間、0／15／30ティックの入力遅延を組み合わせた独立試験。RN05のロック84→42で生存43／90→90／90。RN06、RN08はそれぞれ90／90。414条件の勝率計測には旧ロックを使用した。
- [計測コードの前後比較](telemetry-parity.json)はロック42が入った同一ゲーム状態、シード7244183、23会場。HP・位置・技の時刻を6ティックごとに照合し、変更前と変更後の4,067観測、124命中、勝敗が一致した。[既存回帰の実行結果](regressions.json)も参照。

## 再実行

PythonのPlaywright、Chrome、Lupaを用意し、ラボのルートで実行する。既存のWebラボを使用中でも別ポート・別の保存領域で実行できる。

```powershell
python tools/measure_web_boss_combat.py --arm-companion --read-mechanics --compact-frames --kind weekly --repeat-seeds 5 --port 8983 --output evidence/web-boss-equipped-matrix/weekly
python tools/measure_web_boss_combat.py --arm-companion --read-mechanics --compact-frames --kind stygian --repeat-seeds 5 --port 8984 --output evidence/web-boss-equipped-matrix/stygian
Copy-Item evidence/web-boss-equipped-matrix/weekly/scope.json evidence/web-boss-equipped-matrix/scope.json
python tools/summarize_web_boss_combat.py --path evidence/web-boss-equipped-matrix
python tools/measure_web_boss_combat.py --arm-companion --read-mechanics --compact-frames --kind stygian --skill expert --gear advanced --seed-scheme mixed --repeat-seeds 20 --port 8987 --output work/mixed-seed-extreme
python tools/measure_web_boss_combat.py --game-root PATH_TO_GAME --seed 7244183 --skill expert --gear advanced --party amber --arm-companion --read-mechanics --compact-frames --event-trace --port 8988 --output work/parity
```

旧操作と加入時装備の対照では、幽境の上級・先行装備の同じシードを両編成で再試行し、14組すべての勝敗・所要時間・最終HP・与ダメが一致した。これらの対照を2,070戦の分母から除外した。[重複チェックと試行元のハッシュ](source-receipts.json)に保存した。

生の試行記録は監査ワークツリー `maple-web-combat-audit/maple-lua-lab` にある。`matrix.json` と `extreme-independent.json` のファイル名・SHA-256で試行元を照合できる。主な開幕画面は `evidence/web-boss-combat/openings/`、全23会場の比較画像は `evidence/web-boss-combat/openings-contact.jpg` にある。
