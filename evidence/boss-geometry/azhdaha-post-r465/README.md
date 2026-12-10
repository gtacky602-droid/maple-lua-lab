# 若陀龍王の収録Lua候補

[4場面の前景比較](comparison.png)は、R465のコンポジタが生成したドットを、同じ無地の背景に重ねたもの。左はR465、右は候補。WZ02の左右の床波、WZ04の元素追加、WZ05氷の地割れ、WZ09の吸収最後の一撃を収録した。原神実機からのスクリーンショットは含まない。

### 変更箇所と適用条件

[installer](../../../native/azhdaha-geometry.mjs) は `installAzhdahaGeometry(scripts)`。対象は `MapleLogic010` の `modules["weekly-azhdaha"]` 内の8か所。飛行中の鱗・着弾した瞬間・着弾36〜41tickの二次判定で効果を切り替える。既存の矩形透過用フィールドを利用する。読み取り検査だけを行う `MapleView`、他ボス、ダメージ・刻印の処理、R460の吸収ポーズと描画順は同一。各アンカーは1回のみ許容し、2回目の適用を拒否する。

R463・R464・R465の元の `MapleLogic010.lua` のSHA-256は `3ae4eea489a307d39637914fc952fdc06ef836cac2bd204d00375c9b17d728d5`。どの版から適用しても候補は `b587e55460d9a1c19a884bd7b99d80483514a4ca04640010a6f00f4f57c1fd4b`。全3版の `MapleView.lua` は `94034a8c3038d48bd03b643fffd754522df61a7cdd2767f613b70ecdcf7b35ac`。

| 入力GIL | ファイルのSHA-256 |
|---|---|
| MAPLE_R463.gil | `e2197fdb75ae3d066b141e828985a9b9c5e9028aa6c065b08c3ed7523c45d679` |
| MAPLE_R464.gil | `7bbaca45d2ca1dc36f07529d36baa87b2eb147e6181e2e7c4edb931bd1361841` |
| MAPLE_R465.gil | `6f8fccf5855c151d19847e647bab04be9cada5f8c81f3974151d81bb9cb19591` |

### 判定・表示の照合

[変更前](baseline/geometry.json)は38ケースすべてが8px基準を超え、[変更後](aligned/geometry.json)は全38ケースが合格した。19技 × 2方向 × 各技の全期間を計14,424コマ比較した。受け付け中の判定に対する表示不足は最大0px。表示余剰はWZ09吸収の既存の縁飾りで最大1px。時刻のずれは0コマ。全38ケースで毎tickの攻撃矩形ハッシュが前後一致。[属性別14ケース](extra-forms/geometry.json)でも合格した。

WZ09の本体・装飾は元の動作を採取した。白い発光が消えた後の破片8tickは余韻として色の変化を区別した。WZ07だけはダメージが出るまで従来の床線を使い、攻撃中は高さのある範囲を出す。最初の候補ではWZ07の予告中に12コマだけ合成幅が192pxから176pxへ落ちたため。

### 前景とHPの照合

[技ごとの上限と元版との比較](summary.json)と[全コマ](results.json)。`compositor` の各行は `[tick, R465, 候補]`、各版は `[採用幅, 採用矩形数, 640幅の未調整数, Luaのdraw命令数]`。全体の採用矩形数にはキャラクター・ボスの本体と攻撃効果を含む。矩形数5504は採用結果に適用される。前景の背景にはゲーム内で別に置く3Dオブジェクトを含めない。

### 再検コマンド

```powershell
$base='C:/Users/tacky/Documents/genshin/outputs/maple-native-r465-primal-wings/work/MAPLE_R465/work/readback'
$overlay='work/azhdaha-post-r465'
$proof='evidence/boss-geometry/azhdaha-post-r465'
$env:PYTHONPATH='C:/Users/tacky/Documents/genshin/outputs/lua-limit-break-20261026-r1/work/python'
node native/azhdaha-geometry.mjs $base $overlay
C:/Python314/python -X utf8 tools/audit_native_azhdaha_pixels.py $base $base "$proof/baseline"
C:/Python314/python -X utf8 tools/audit_native_azhdaha_pixels.py $base $overlay "$proof/aligned"
C:/Python314/python -X utf8 tools/audit_native_azhdaha.py $base $overlay work/wz0.json --only WZ01 WZ03 WZ05 WZ07 WZ05.cryo
C:/Python314/python -X utf8 tools/audit_native_azhdaha.py $base $overlay work/wz1.json --only WZ02 WZ04 WZ06 WZ08 WZ05.electro
C:/Python314/python -X utf8 tools/audit_native_azhdaha.py $base $overlay work/wz2.json --only WZ09 WZ10 WZ11 WZ04.infused WZ10.hydro
C:/Python314/python -X utf8 tools/audit_native_azhdaha.py $base $overlay work/wz3.json --only WZ12 WZ14 WZ11.cryo WZ12.cryo
C:/Python314/python -X utf8 tools/summarize_azhdaha_native.py $base $overlay $proof --shards work/wz0.json work/wz1.json work/wz2.json work/wz3.json
C:/Python314/python -X utf8 tools/render_native_azhdaha_comparison.py $base $overlay "$proof/comparison.png"
```

旧版の画素検査のみ、確認済みの表示差があるため終了コード1となる。ほかのコマンドは終了コード0。画素検査の観測用処理はメモリ内だけで付け加える。GILの書き出し・実機でのプレイはこの比較に含まない。
