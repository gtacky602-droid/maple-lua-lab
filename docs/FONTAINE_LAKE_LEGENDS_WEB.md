# フォンテーヌの湖辺の任意戦

[ローカルLuaラボ](http://127.0.0.1:8983/)で本編を開始し、Mの地図で「フォンテーヌ」から「狩場・任意戦」を選ぶ。2戦とも通行Lv100。入口の門でFを押して挑戦し、戦闘中は入口側のFで退ける。いったん外へ出て入り直すと、新しい一戦が始まる。討伐記録はセーブに残る。

| 挑戦 | 入口 | 攻撃の読み方 |
| --- | --- | --- |
| 湖辺のヴィヴィアン | フォンテーヌ廷・市外北の坂 → ヴィヴィアンの湖岸 | 青い線の低い水波を跳んで越える。二波のときは先に来る波から順に避ける。最後は足元に広い波の予告が出る。 |
| 湖辺のニニアン | フォンテーヌ南部・西岬の洞口 → ニニアンの湧水棚 | 緑の縦長の予告から横へ離れる。低い押し波はジャンプで越えられる。二つの予告は番号順に発動する。 |

同じLvでも避け方が異なるよう、攻撃と足場をラボ用に設計した。通常ルートから分かれる任意戦で、日次の討伐数には含まれない。青い波は本体から離れて進み、予告で示す全体の道筋と、現在当たる範囲が画面で分かれる。敵HP、予告時間、報酬は試作値。 [Sitesの配置案](../design/world/encounters.json) · [公式の水の幻霊の紹介](https://genshin.hoyoverse.com/en/news/detail/112690)

## M地図の戦闘比較

会場をM地図で選び、「この地点の背景を比較」から「戦闘の場面」を開く。ヴィヴィアンは「続いてくる二波」、ニニアンは「湧水と浅い返し波」の予告、1段目、2段目、反撃の隙を選べる。構えと攻撃には採用済み第5稿Aの単眼を使う。2戦の床の番号を濃紺の地に表示する。ヴィヴィアンの二波は同じ方向に進むので、番号を上下に離した。

獲得済みLv100で6種類の技と計8段を確認し、両方を討伐して討伐記録を保存から復元した。Chromeで8場面の元PNGと矩形3画質をそれぞれLuaの描画と画素単位で照合した。画角内の矩形数は標準版から16色版で41.8〜46.5%減った。 [実戦と描画の記録](../evidence/earned-fontaine-lake-legend-scenes.json)

再現は `python -X utf8 tools/build_fontaine_land_legend_scenes.py --lake`。既定のセーブはフォンテーヌの本編を進める `test_fontaine_fresh_route.py` が生成する。Chromeでは起動したラボの `LAB_URL` を指定し、`node test_fontaine_field_scenes.mjs --fontaine-lake-legends` で比較する。

## 共闘

入口で協力部屋を作り、参加者それぞれがLv100で門を通ると同じ戦闘に入る。HPと予告を共有し、命中は各参加者の位置と高さで判定する。予告線に濃紺の縁を付け、仮背景の水面でも境界が読めるようにした。各自の有効打と討伐時の位置が報酬に反映される。 [共闘の始め方と検証](COOP_WEB_PREVIEW.md#湖辺のヴィヴィアンとニニアンの共闘)

## ドット絵と軽量化

本人が選んだ第5稿A案を両方の戦闘に採用した。待機絵は選定時の画素と同じ。構え・攻撃でも半月形の眼と5色の配色を保ち、ヴィヴィアンは頭の上下と左腕の伸び、ニニアンは両腕の持ち上げと振りで動きを見せる。同一の縮尺で切り替え、Luaで待機・構え・攻撃の切り出しと床位置を確認した。 [6ポーズの比較](../evidence/lake-legend-a-poses.png)

ギャラリーでA案とB案を比較できる。A案は少ない色で大きな面を作り、B案は斜め向きの腕と重なりで奥行きを出す。どちらも濃藍の縁に青白い半月形の眼を一つ置いた。ヴィヴィアンは頭と胴のすき間、ニニアンは左右の腕の先が読める形を優先した。 [ラボで全稿を比較](http://127.0.0.1:8983/bosses-art.html?q=湖辺の&zoom=1) · [同じ背景・高さ114pxの元PNGと16色比較](../evidence/lake-legend-idle-v5-comparison.png)

軽量16色の矩形はヴィヴィアンが第4稿493、A案191、B案1,068。ニニアンが1,086、224、1,389。青い仮背景でA案は眼が残りやすく、B案は水の厚みが残る一方で顔の明るい部分が小さくなる。Chromeで全4候補の表示、3設定と390px幅を確認した。 [描画の計測](../evidence/lake-legend-idle-v5-browser.json) · [参照の記録](FONTAINE_LAKE_ART_REFERENCES.md)

第4稿は、水形タルパや北風の王狼と同じ大きさで旧稿を比べて制作した。第3稿で強かった金色の目と黒い外周の面積を減らし、青い水の明暗で厚みを描いた。ヴィヴィアンは縦に浮く胴と小さな頭、ニニアンは左右の重い腕と中央の顔。どちらの目も小さな青白い発光として残す。初稿と第2・3稿もギャラリーにある。背景はラボ用の仮画像。 [旧作と同寸の比較](../evidence/lake-legend-art-style-v4.png) · [6ポーズの比較](../evidence/lake-legend-art-v4-poses.png) · [公式の紹介図と2D資料](FONTAINE_LAKE_ART_REFERENCES.md) · [制作時に確認した出典](../evidence/lake-legend-art-v4-sources.json)

本編と通常個体が共用する待機絵では、16色版の目元だけをA案の元PNGに合わせた。ヴィヴィアンは全身191矩形から213矩形、ニニアンは224矩形から248矩形。元の水色パレットで、発光部の下側が細くなる形と濃い縁を描く。配置プレビューでは目元を4倍に拡大し、元PNG、32色版、従来の16色版、補正後を同じ範囲で見比べられる。 [ヴィヴィアン](../map-art.html?node=vivianne-legend-bank&placements=live#sharedLegendArt) · [ニニアン](../map-art.html?node=ninianne-legend-bank&placements=live#sharedLegendArt)

## 検証

Luaで通行Lv100の境界、6行動、移動する水波の命中範囲、退路と入り直し、報酬とセーブを確認した。移動・ジャンプ・通常攻撃の自動入力で最大HPから討伐した検査では、ヴィヴィアン80.83秒、ニニアン87.20秒。別の命中検査では位置とHPを固定して比較した。 [Luaログ](../evidence/sites-branch-legends-lua.json)

ChromeでM表示、実際の門、予告、両方の退路と再挑戦、待機絵の左右比較を確認した。両方の戦闘で同じ場面を一時停止し、標準矩形描画と軽量16色を比較した。描画指示数はログを参照。 [Chromeログ](../evidence/sites-fontaine-lake-legends-a-browser.json) · [ヴィヴィアンPNG](../evidence/vivianne-legend-a-field.png) · [軽量16色](../evidence/vivianne-legend-a-light.png) · [ニニアンPNG](../evidence/ninianne-legend-a-field.png) · [軽量16色](../evidence/ninianne-legend-a-light.png)

再検証は `python -X utf8 test_branch_legends.py`、Chromeの確認は `$env:LAB_URL='http://127.0.0.1:8983/'` を設定して `node test_branch_legends.mjs --lake`。

共闘の再検証は、ソロ試験でセーブを生成した後に `python -X utf8 test_coop_lake_legends.py` を実行する。Chromeは共闘を実行するサーバーに `LAB_URL` を設定し、`node test_coop_branch_legends.mjs --lake` で二人分の受け取りと再戦を検査する。
