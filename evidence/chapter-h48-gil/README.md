# R454診断版のGIL容量と灯籠の火袋

同じ長さの比較専用名を付けたR454を対照に、h48c32のビットマップだけを差し替えた。枝傘と灯籠の両方を差し替えても、GILの減量幅は約1.4 KB（0.007%未満）。描画矩形の削減は[前回のR454描画試験](../chapter-h48-budget/README.md)で別に測った。

|比較用名の末尾|枝傘|灯籠|GIL（バイト）|対照との差（バイト）|
|---|---|---|---:|---:|
|BASE|R454|R454|21,552,737|0|
|BRCH|候補|R454|21,551,812|−925|
|LAMP|R454|候補|21,552,307|−430|
|HALO|R454|周囲2pxも保護|21,552,267|−470|
|BOTH|候補|候補|21,551,382|−1,355|
|PAIR|候補|周囲2pxも保護|21,551,342|−1,395|

元のR454は21,552,742バイト。比較専用名が5文字短い分を対照で取り除いた。各GILを再び開き、負荷 high、Lua 57本の並びとID、全Luaの本文を照合した。差し替え対象は MapleArt023 のh48データ6行、両ボス同時の版で12行。既存Lua検査の結果と、名称とLuaを除く全トップレベルフィールドのバイト列が一致した。[容量とSHA-256・読戻し](comparison.json)・[コンテナ検査](container-checks.json)

## 火袋が見えにくくなる場所を調べた結果

設定資料に基づき描画側で火袋の範囲を指定している4姿勢（待機、左右への揺れ、決勝姿）を、拡大率1.0・1.4、画面幅624・640、左右向きの合計32条件で照合した。火袋内の延べ21,202表示画素は両案とも現行と同色だった。このうち橙系は10,057画素。灯り本体に差が出た観測は0/32だった。残る2姿勢は火袋の範囲指定がなく、この集計に含まれない。

[火袋周辺の拡大画像](lantern-firebox-detail.png)では左から現行・通常候補・周囲2px保護候補・各候補の火袋内差分を並べた。灰色は一致する画素。[全身に差を重ねた画像](lantern-firebox-context.png)では黄枠が火袋の範囲、水色がその外側で色の変わった画素。左右に揺れた姿や決勝姿では、火袋を囲む胴などに差がある。画像には各姿勢で差が最も多い条件を採用した。[各条件の観測数と差分数](lantern-firebox-detail.json)

火袋の周囲が洞穴の明暗とどう重なるか、動かした時の読みやすさは原神実機で未確認。GILはすべて比較専用で、今回の制作・読戻し・描画はオフラインで行った。

## 洞穴の影と光で6姿勢を見比べる

比較用GIL（BASE・LAMP・HALO）から収録モジュールを取り出し、SHA-256を照合してから描画した。3列は左から現行・1,200矩形・周囲2pxも保護した1,200矩形。上段と下段に、稲妻の海蝕洞で使う背景プレビューの影と光を配置した。背景の位置と足元を揃え、描画幅640、倍率1.4、左右反転なしで比較している。

[待機と決勝姿を並べた画像](lantern-cave-idle-final.png) · [6姿勢を順に見る](lantern-cave-poses.webp) · [姿勢別の測定結果](cave-pose-results.json)

6姿勢×背景2か所の外周延べ9,188画素について、ドットと背後の色の差をΔE00で測った。両候補とも、現行との変化は測定精度0.001以内だった。胴体内部の色の違いは上の全身差分で確認できる。6姿勢の切り替えは各1.2秒の比較表示で、原神ソロの戦闘時の明暗や実際の技の速度は別途確認する。

## 再現

GIL比較の入力は/maple-native-r454-canopy-protected/R454_CANOPY_PROTECTED.gil（プロジェクトのoutputs以下）。保存先には、同じファイル名がまだない新規フォルダを指定する。既存のGILは上書きしない。

```powershell
node tools/compare_chapter_h48_gil.mjs C:/Users/tacky/Documents/genshin C:/Users/tacky/Documents/genshin/outputs/maple-h48-gil-comparison
python tools/compare_h48_firebox.py C:/Users/tacky/Documents/genshin/outputs/maple-native-r454-canopy-protected/R454_CANOPY_PROTECTED.gil evidence/chapter-h48-budget evidence/chapter-h48-gil
python tools/compare_lantern_cave_poses.py C:/Users/tacky/Documents/genshin C:/Users/tacky/Documents/genshin/outputs/maple-h48-gil-comparison evidence/chapter-h48-gil
```
