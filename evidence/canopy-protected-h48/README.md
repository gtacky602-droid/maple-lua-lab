# 枝傘の色整理候補・h48c32限定

**通常表示の待機で、最終前景は5471個・幅624から4536個・幅640へ。** 全6姿勢を通る1100tickを通常のLua更新で再生した。候補の最重フレームは反撃の隙（recover）、199tickの4808個。上限5504に対する余裕は696個あり、全tickで640幅を維持した。原神を起動したPCでの実測は元のR450に限る。候補はR450に収録された最終レンダラーと、候補の圧縮ビットマップを組み込んだMapleArt023をローカルで実行した。

|姿勢|元の640幅での最大|候補の640幅での最大|候補の最小余裕|候補の最大時tick|
|---|---:|---:|---:|---:|
|idle|5913|4695|809|28|
|sporeWarning|5786|4388|1116|76|
|sporeRelease|5757|4534|970|118|
|recover|6181|4808|696|199|
|jump|6064|4525|979|949|
|landing|6260|4680|824|426|

1100tickの主人公HP・同行HP・ボスHP・カメラ・姿勢の履歴は元版と一致した。灯籠外殻3389個、決勝3399個は元版と候補で前景画像のSHA-256も一致。データは [受入結果](acceptance.json) と [全フレーム](frame-counts.json) に収録した。

## 画質と選定理由

輪郭の内側1画素、目を含む顔、傘の芯、足元2列を原色のまま保護。ほかは5×5画素の近傍で近い色へ寄せ、色が孤立している前景画素の最大3.6%だけに広い色差を許した。変換後に顔・接地マスク内のRGBA一致を照合した。6姿勢の輪郭IoUは1.0、足元・横アンカーのずれは0px、色差中央値は0、95パーセンタイルは8.51〜8.94。色差はCIEDE2000を用いた。[変更画素と保護部位の比較](protected-poses.png)

同じ624幅で元版と候補を最終合成すると、指定範囲300×205画素（床と周辺マークを含む）の差は4222画素、前景マスクIoUは1.0、色差P95は8.77。幅を自動選択した最終画面どうし（624→640）の比較では8295画素、マスクIoUは0.976、色差P95は40.48。後者にはラスタライズ位置の変化が含まれる。新候補の原神画面で色と輪郭を確認する際は両方の数値を参照する。

|待機での候補|合成幅|最終前景|6姿勢で最大の色差P95|
|---|---:|---:|---:|
|soft|640|5476|2.88|
|bounded|640|4944|7.95|
|tail|640|4536|8.93|
|strong|640|4529|10.43|

強い色整理は最終前景4529個まで下がる一方、色差上限9を超えた。採用試験用はtail。比較値の全件は [候補別の結果](tradeoffs.json) にある。

**素材矩形の予算は未達。** h48c32の6姿勢は2717〜3302個で目標1200個を超える。軽量h32c16の試作も目標600個に届かず、正式候補ではlegacyとh32c16を元のまま保った。[品質ゲート18件](gate/metrics.json)

## 組み込み

共有ラボは [輪郭・顔・足元を保護したビットマップ](../../assets/canopy-fungus-sheet-poses-v2-protected.json) を読み込む。SHA-256は `cb9d41a986bcb557b8d97f33abbf0a5586fcdca1fa2c1f71cc9bba4efd4ffdfb`。原神版は元アセットと更新版を native/canopy-protected-h48.mjs の installCanopyProtectedH48(source,base,candidate) へ渡す。MapleArt023の6行を置換し、元バイト・姿勢名・アンカー・対象外の画質が違うと停止する。R450診断版とMAPLE_R452標準版を起点に適用を検査した。

再現手順（ラボのルートから）。R450のGIL・readback・R393ハーネスおよび従来のLupa実行環境を使用する。最後の検査コマンドは元のGILを読み出し、対象モジュールだけをモック実行時に差し替える。

```powershell
python -X utf8 tools/canopy_protected_cleanup.py assets/canopy-fungus-sheet-poses-v2.json work/candidates
python -X utf8 tools/select_canopy_cleanup.py assets/canopy-fungus-sheet-poses-v2.json work/candidates/tail.json work/selected.json
node test_canopy_protected_h48.mjs <R450のMapleArt023.lua> assets/canopy-fungus-sheet-poses-v2.json work/selected.json work/selected-MapleArt023.lua
python -X utf8 tools/verify_canopy_protected.py <R450のGIL> work/selected-MapleArt023.lua assets/canopy-fungus-sheet-poses-v2.json work/selected.json work/accepted
```
## R454の原神ソロ

診断版R454_CANOPY_PROTECTEDで、負荷要求レベル「高（4000 / 4000）」と3場面を撮影した。

| 場面 | 素材の矩形数 | 前景使用数 / 5,504 | 描画幅 |
|---|---:|---:|---:|
| 枝傘の待機 | 4,754 → 3,193 | 5,471 → 4,536 | 624 → 640 px |
| 灯籠の外殻 | 1,482 | 3,389 | 640 px |
| 灯籠の決勝 | 1,445 | 3,399 | 640 px |

枝傘の正面寄りの側面で目と傘の輪郭、足元を確認した。ボスHPは375/375、主人公HPは98/140。灯籠の外殻46/46、決勝28/28も表示された。灯籠の素材と前景使用数はR450と一致した。

標準版MAPLE_R454は高で書き出し、Lua57本を読み戻した。差分はMapleArt023のみ。GILはMAPLE_R452より6,550バイト小さく、既存のフィールド50件、週ボス16件、通常敵7地点175コマが通過した。[原神の撮影と回帰](native-r454.json)
