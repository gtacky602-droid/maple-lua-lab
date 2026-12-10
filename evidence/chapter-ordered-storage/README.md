# 枝傘の格納方法と灯籠の実戦描画負荷

枝傘の12,636矩形を描画順ごと復元し、#439と同じ絵・同じUI書込みでR476の標準より2,262 B小さい診断GILを作れた。灯籠は全6姿勢が1,200矩形に収まり、3つの戦闘再生でUI書込みが減った。決勝の2コマに保護画素の差が残る。どちらも原神実機への取り込みはこの診断に含めていない。

## 枝傘

| R476と同じ長さの版名 | GILバイト | 標準との差 |
|---|---:|---:|
| 標準の等長名対照 | 21,595,553 | 0 |
| #439の明示矩形 | 21,619,882 | +24,329 |
| 5列の差分と色番号 | 21,603,886 | +8,333 |
| 空間順に格納して色順を復元 | 21,601,483 | +5,930 |
| indexed画像から重ね描き手順を再計算 | 21,593,652 | −1,901 |
| 結合先番号から復元 | 21,597,276 | +1,723 |
| 結合先番号＋同じ6姿勢のlegacyを可逆再圧縮 | **21,593,291** | **−2,262** |
| legacyの可逆再圧縮だけを行った標準対照 | 21,591,568 | −3,985 |

結合先番号は、標準の行走査で得た各色の矩形をいくつ前の矩形に重ねるかを記録したもの。0は新しい矩形を開く。最後に顔・傘・足元の補修用矩形を元の順に付ける。複合候補の容量削減にはlegacyの再圧縮が寄与する。同じ再圧縮条件を両方に適用すると、結合先番号版は1,723 B大きい。診断GILごとに負荷「高」、57本のLua、対象スクリプト以外のソースとコンテナフィールドの一致を読み戻した。[容量・SHA256](stages.json)・[legacyとh32の全12姿勢・品質組み合わせの描画順](fallback-order.json)

全候補の矩形座標・寸法・RGBを明示矩形と照合し、6姿勢の順序付きSHA256は `e10d3e6eb1963822fdaa9e8c438842a9da765191cd2c0ba8ef7992a8d882867a`。1,100コマの姿勢・矩形数・前景・幅・UI書込み・HP・カメラは全行で#439と一致。前景最大4,477、幅640、UI書込み867,130回（標準1,032,946回から16.1%減）。実戦で現れる38通りの位置と大きさで保護部・輪郭の差は0。原画との色差・接地・左右48条件は[同じ矩形を使う#439の検査](../canopy-regional-r476/README.md)にある。[全コマ](canopy-frames.json.gz)・[候補別集計](canopy-cost.json)・[投影検査](projection.json.gz)

| 6姿勢を初めて復元したとき | CPU時間中央値 | 1姿勢の最大 | GC停止中の割当増 | 回収後の保持増 |
|---|---:|---:|---:|---:|
| 標準 | 26 ms | 5 ms | 7,199 KiB | 2,783 KiB |
| #439の明示矩形 | 29 ms | 7 ms | 4,049 KiB | 2,006 KiB |
| 結合先番号＋legacy再圧縮 | 46 ms | 12 ms | 10,501 KiB | 2,006 KiB |

表の3条件を交互に実行し、毎回新しいLua VMで3回測定した。回収を止めた6姿勢合計の割当増は、初期化中の実機メモリ最大値とは区別する。重ね描きを都度再計算する案は別の3回で中央値316 ms、1姿勢最大62 msだった。実戦向けの候補は結合先番号＋legacy再圧縮。原神版では初回姿勢切替の引っかかりと一時メモリが確認点になる。[採用候補の全測定](paired-decode.json)・[再計算案](recipe-decode.json)・[5列案](decode.json)・[空間順案](spatial-decode.json)

## 千化け大灯籠

R454に保存した物語チェックポイントをR476の収録Luaで各1,100コマ再生した。接近条件では開始時に主人公を敵の20単位手前に置き、通常のAIが出す「折りたたみ」も採取した。1体・3体同時・決勝・勝利後の全6姿勢を観測。表示されないコマも集計に含めた。決勝では本体が出た249コマのうち164コマがひび割れ、85コマが勝利後。書込みは本番のpaintOrderedがUI設定関数を呼んだ回数。[全コマ](lantern-frames.json.gz)・[姿勢ごとの前景と幅](lantern-cost.json)

| 条件 | 標準→halo2のUI書込み | 前景最大 | 投影した保護部 |
|---|---:|---:|---|
| 殻・通常開始 | 180,056→174,800 | 4,033→3,894 | 差0 |
| 殻・接近開始 | 378,406→305,822 | 4,915→4,729 | 差0 |
| 決勝 | 92,599→80,476 | 3,404→3,175 | tick 37と72で最大2画素 |

全コマの輪郭差は0。halo2のGILは基準より470 B小さい。過去の固定48条件では、ひび割れ2条件・勝利後1条件で最大4画素がずれる。決勝の保護部を補修してから採用を再判定する。[決勝2コマの拡大と差分](lantern-final.png)・[固定48条件](../chapter-h48-budget/lantern-halo2/r454-zoom.json)

## 再現

Pythonの作業環境は既存のラボと同じ。可逆圧縮の生成時だけPythonのzopfli 0.4.3を使用し、実行側は既存のDEFLATEデコーダを使う。入力はR476標準GIL、同版の読戻し、R454_CANOPY_PROTECTEDのMapleView.lua。各GILの生成先は新しいフォルダを指定する。

```text
python tools/pack_chapter_ordered.py evidence/canopy-regional-r476/layers.json.gz planar.json
python tools/pack_chapter_ordered.py evidence/canopy-regional-r476/layers.json.gz spatial.json --trials evidence/canopy-regional-r476/view-trials.json.gz
python tools/pack_chapter_recipe.py evidence/canopy-regional-r476 recipe.json --zopfli
python tools/pack_chapter_recipe.py evidence/canopy-regional-r476 guide.json --zopfli --guide
python tools/repack_chapter_fallbacks.py assets/canopy-fungus-sheet-poses-v2-protected.json fallback.json
node tools/build_chapter_ordered_diagnostics.mjs <genshin> <R476.gil> <out> PAIR guide.json fallback.json
python tools/audit_chapter_fallback_order.py <R476読戻し> <out>/PAIR fallback-order.json
python tools/bench_chapter_ordered.py <R476読戻し> <#439明示矩形読戻し> <out>/PAIR times.json
python tools/audit_canopy_standard_cost.py <R476読戻し> <R454診断MapleView.lua> <結果> --overlay <out>/PAIR
```

他の格納案はPAIRの位置にPACK・SORT・RECP・FASTと対応するJSONを指定する。灯籠はLAMPと `evidence/chapter-h48-budget/lantern-halo2/lantern-h48.json` を指定する。描画計測は `--case LanternShell`・`LanternClose`・`LanternFinal` で基準と候補を比較し、同じ3条件を `audit_canopy_combat_masks.py` に渡して保護画素を照合する。
