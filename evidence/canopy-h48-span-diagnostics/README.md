# 枝傘の大キノコン h48c32

**色・透明部・顔・傘の芯・輪郭・足元を保つ条件では、最少の候補は1ポーズ2,069〜2,534矩形だった。6姿勢の合計は従来の試作16,863個から13,801個へ18.2%減少。1,200個に達した姿勢は0件。** 下表は素材を読み戻して実際に発行した本体矩形数。推定した上限・下限ではない。

| 姿勢 | 標準R454 | 前回の試作 | 行単位の色整理 | 保護部を固定した重ね描き |
|---|---:|---:|---:|---:|
| 待機 | 3,193 | 3,055 | 2,890 | 2,481 |
| 胞子の予兆 | 2,717 | 2,503 | 2,309 | 2,069 |
| 胞子の放出 | 2,926 | 2,780 | 2,616 | 2,267 |
| 跳躍 | 2,844 | 2,648 | 2,463 | 2,166 |
| 着地 | 3,018 | 2,794 | 2,579 | 2,284 |
| 反撃の隙 | 3,302 | 3,083 | 2,907 | 2,534 |

### 原画と拡大表示

#394の既存ビットマップから始め、上下の行で同色の区間をつなげられる位置を選んだ。#376の顔・傘の芯・輪郭・足元のマスクを固定し、候補は原画と標準R454の両方について CIEDE2000 の中央値3.5以下・P95が9以下、輪郭IoU 0.96以上、アンカーと接地差1px以下で選んだ。固定部と透明度は全画素一致。候補の中央値は全姿勢0、原画に対するP95は最大8.981。圧縮したパレットを直接RGBAへ展開した画像と、矩形の描き戻しを別経路で照合した。[色整理の全候補](search.json)

次に、保護部の周り1pxに触れる矩形はそのまま残し、内側だけを重ね描きにした。実際のGILで使える `rect` 形式を6姿勢だけに使った。再読込したLuaの矩形をRGBAに戻し、透明背景を含む画像全体が行単位の候補と一致することを確認した。[姿勢別のRGBAハッシュ](packed-layer-rgba.json)

R454の描画器で左右・通常と1.5倍・幅624と640を組み合わせた48条件では、標準R454との保護部分の差は全条件0px。本体の輪郭IoUは1.0、接地差は0px、色差P95の最大は8.0551。拡大時の丸めを含むため、素材のRGBAが同じでも最終表示が変わる場合がある。保護せず全体を重ねた対照は1,778〜2,193矩形まで減ったが、各姿勢の保護位置の差は最大73〜107表示pxだった。以前の粗いブロック塗りは1,200個以下に届く反面、原画との色差P95が45.79〜50.87だった。[保護幅別の試験](layer-trials.json) · [R454と今回の6姿勢の比較画像](packed-layer-comparison.png) · [粗い塗りの対照](../chapter-h48-budget/canopy-size-color-tradeoff.json)

### 描画1回の負荷とGIL容量

| 対象 | 現行R454 | 行単位の色整理 | 保護部を固定した重ね描き |
|---|---:|---:|---:|
| 待機の最終前景 | 4,536 | 4,296 | 4,288 |
| 戦闘1,100コマで最も多い前景 | 4,808 | 4,515 | 4,504 |
| 採用描画幅（全コマ） | 640 | 640 | 640 |
| 同じ長さの名前で書き出したGIL | 21,552,737 B | 21,551,202 B | 21,587,031 B |
| 対照との差 | 0 | −1,535 B | +34,294 B |

前景の上限は5,504。重ね描きで行単位の候補からさらに減るのは、待機の最終前景で8個、最重コマで11個。矩形が覆い合う部分は、最後に画面の色をまとめる段階で同じ色へ統合される。1,100コマで主人公・同行者・ボスのHP、姿勢、カメラの履歴が基準と一致した。各比較用GILは高、Lua57本のID・順序と内容を読み戻し、差分をMapleArt023のh48c32用6行に限定した。[描画と容量の結果](results.json) · [全コマの前景数](guardedLayers-frames.json)

同じPCのLua 5.3で各姿勢6回のウォームアップ後、3案を順番に入れ替えて各33回計測した。フレームの作成から前景の合成までの中央値は、待機で12.845→12.149→11.794ms、反撃の隙で16.497→15.832→13.877ms。待機のP95は14.693→13.943→17.448msで、末尾のばらつきは残った。この計測に原神のUI送信やGPUの描画時間は含まれない。[全測定値](timing.json)

どちらも診断用のローカル候補。標準ステージへの収録と原神ソロでの目視は未実施。

### 再現

ラボのルートから、既存のR454診断GILと検証用Python環境を使う。出力先は新規フォルダを指定する。

```powershell
$project='C:/Users/tacky/Documents/genshin'
$base="$project/outputs/maple-native-r454-canopy-protected"
$gil="$base/R454_CANOPY_PROTECTED.gil"
$assets='assets/canopy-fungus-sheet-poses-v2-protected.json'
$work='work/canopy-spans-repeat'
$env:PYTHONPATH="$project/outputs/lua-limit-break-20261026-r1/work/python"
python -X utf8 tools/fit_canopy_native_spans.py $work
python -X utf8 tools/check_canopy_guarded_layers.py "$work/canopy-h48.json" $gil $work
node tools/compare_chapter_h48_gil.mjs $project "$work/indexed-gil" "$work/canopy-h48.json"
node tools/compare_chapter_h48_gil.mjs $project "$work/layer-gil" "$work/canopy-h48.json" "$work/layers.json"
node test_canopy_protected_h48.mjs "$base/work/R454_CANOPY_PROTECTED/work/readback/MapleArt023.lua" $assets "$work/canopy-h48.json" "$work/indexed.lua"
python -X utf8 tools/audit_chapter_h48_zoom.py $gil $work --only canopy
python -X utf8 tools/check_canopy_guarded_layers.py "$work/canopy-h48.json" $gil $work --verify-packed "$work/layer-gil/MapleArt023.lua"
python -X utf8 tools/verify_canopy_protected.py $gil "$work/indexed.lua" $assets "$work/canopy-h48.json" "$work/indexed-combat"
python -X utf8 tools/verify_canopy_protected.py $gil "$work/layer-gil/MapleArt023.lua" $assets "$work/canopy-h48.json" "$work/layer-combat"
python -X utf8 tools/time_canopy_frame.py $gil "$work/indexed.lua" "$work/layer-gil/MapleArt023.lua" "$work/timing.json"
```
