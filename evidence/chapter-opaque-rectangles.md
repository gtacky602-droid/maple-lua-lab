# 枝傘と灯籠の不透明矩形の比較

元の32色または16色の画素面を復元し、同じ `[x,y,w,h,color]` 命令の並べ方を比較した。36グリッドすべてで最終画素のRGBAが一致し、背景に抜ける穴は全工程で塗っていない。以下は6姿勢の合計。画面1枚の総描画負荷とは別に計測した。

|素材|画質|既存の縦結合|最大矩形のみ|不透明な塗り重ねを含む最少候補|
|---|---|---:|---:|---:|
|枝傘|legacy|33325|33333|24251|
|枝傘|h48c32|28819|28806|21183|
|枝傘|h32c16|13924|13876|9883|
|灯籠|legacy|13680|13571|9940|
|灯籠|h48c32|8313|8252|6195|
|灯籠|h32c16|3559|3547|2648|

最大矩形は色ごとの連結領域をヒストグラムで走査する。塗り重ね候補では、あとから必ず上書きする不透明色に限って、同色の矩形間のすき間を埋める。透明画素または確定済みの色を含む結合は棄却する。全候補を画素単位で照合し、矩形数が同じか増えた場合は既存の列を優先する。半透明色は入力時にエラーにする。

実行例（ラボのルートから）

```powershell
python -X utf8 test_opaque_rectangles.py
python -X utf8 tools/compare_sheet_rectangles.py --output work/opaque-rect-candidates assets/canopy-fungus-sheet-poses-v2.json assets/lantern-chapter-sheet-poses-v1.json
```

コマンドは素材ごとに比較用JSONを書き出す。姿勢名、足元を定める `anchorX` と `box`、元シートの領域を保持し、各画質の `profiles.*.runs` に順序付き矩形を収録する。全姿勢の件数とSHA-256は [検証結果](chapter-opaque-rectangles.json) にある。

標準描画へ採用する候補箇所は、Web側では `packed_poses.py` の `load_bitmap_poses`、原神版では `native/chapter-sheet-profiles.mjs` の `installChapterSheetProfiles`。現状はどちらも画素面を渡してランを生成するため、変更時は塗る順序を保ったランを両方に渡すこと。実画面でのサブピクセル丸め・反転・クリップ・半透明フェードを確認し、データ転送やGILサイズへの影響も測る必要がある。オフラインの画素一致と矩形数を今回の検証範囲とした。
