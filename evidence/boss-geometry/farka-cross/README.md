# R523 ファルカの交差斬り

単独のFK04は初段の121コマ前、FK07-Aから続くFK04は96コマ前に、斬線の方向と位置が決まる。R522はどちらも初段の54コマ前に表示され、序盤は旅人の位置を追っていた。二本とも予告中は金、初段の判定中は橙、二段目の判定中は青緑で輪郭を描く。実際に当たる技内時刻は54〜59、66〜71コマ。無操作の比較で両版の被弾時刻・残HP・ボスの移動は一致した。

| 確認した項目 | 結果 |
| --- | --- |
| 左右、中央と壁際、単独と連携 | 8ケース・1,248コマ、危険域の輪郭と実判定のずれ0px・0コマ |
| 体の境界 | 足の高さ4通り、内外0.01pxを含む160サンプルでWeb・旧収録・新収録が一致 |
| 通常入力の退避 | 地上4距離・空中・高台、反応15/24＋入力遅延0/15/30コマ。少なくとも1経路が無傷の条件254→288/288。歩行だけでも210→288 |
| 最終前景 | 抽出した新収録の8画面は幅640。予告そのものは中央で最大620矩形 |
| 回帰 | 高で57本を読み戻し、変更はMapleLogic013のみ。フィールド50・週ボス16・通常敵7地点175コマ合格。FK01の350ケースは両版で出力SHA256が一致 |
| 通し戦・実機 | 別のP2試験では反応15＋遅延15、反応24＋遅延30の各4戦で候補のFK04被弾0、通し勝利0。標準版の原神ソロ実機は未確認 |

Chromeでゲームの実描画に同じLuaフレームを渡した画像で、予告の二本線と、時間をずらして当たる二色を確認できる。[予告](web-solo-1--1-chrome.png)・[初段](web-solo-1-54-chrome.png)・[二段目](web-solo-1-66-chrome.png)・[連携の予告](web-chain-1--1-chrome.png)。収録Luaの比較は[旧版の初段](old-solo-1-54.png)と[新版の初段](packed-solo-1-54.png)。[実判定との重ね描き](FK04-R-solo-480-mask.png)・[幾何・表示枠の実測](results.json)・[境界](contact-edges.json)・[入力ログ](input-traces.json.gz)・[Chrome画素](chrome.json)・[高の読み戻し](MAPLE_R523-build.json)。

再検査にはR522とR523のGILを順に渡す。

    python tools/check_farka_cross.py $r522Gil $r523Gil
    python tools/check_farka_cross_edges.py $r522Gil $r523Gil
    python tools/check_farka_cross_canvas.py "$r523Output/evidence/browser-frames.json.gz"
    python tools/audit_farka_opening.py "$r523Output/evidence/fk01-r523.json" --gil $r523Gil
    python tools/report_boss_geometry_coverage.py --check

FK01の旧版・新版の検査出力SHA256は 496cded997db47265475e81934a8852de76b469b37aa29246b44252aa80405fd。反応と入力遅延の格子は操作経路の検査に使い、勝率の分母には使わない。
