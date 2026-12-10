# ボス別の判定照合

本番Luaを呼んで危険表示と被弾形状を測定した範囲。1行が1体。通常入力での退避は [入力試験](reaction-routes.md)、画素差と発動区間は [全コマの集計](results.json) にある。

| ボス | 対象数 | 測定済み | 未測定 |
|---|---:|---|---|
| weekly/dvalin | 8 | WD03 | WD01、WD02、WD04、WD05、WD06、WD07、WD08 |
| weekly/andrius | 11 | WA10 | WA01、WA02、WA03、WA04、WA05、WA06、WA07、WA08、WA09、WA11 |
| weekly/surveyor | 9 | TS01、TS02、TS03、TS04、TS05、TS06、TS07、TS08、TS09 | — |
| weekly/loom | 4 | LW01、LW02、LW03、LW04 | — |
| weekly/childe | 12 | — | WC01、WC02、WC03、WC04、WC05、WC06、WC07、WC08、WC09、WC10、WC11、WC12 |
| weekly/azhdaha | 19 | — | WZ01、WZ02、WZ03、WZ04、WZ04.infused、WZ05、WZ05.cryo、WZ05.electro、WZ06、WZ07、WZ08、WZ09、WZ10、WZ10.hydro、WZ11、WZ11.cryo、WZ12、WZ12.cryo、WZ14 |
| weekly/signora | 17 | — | WS01、WS02、WS02.seeking、WS03、WS04、WS05、WS05.pyro、WS06、WS07、WS09、WS10、WS10.long、WS11、WS12、WS13、WS13.giant、WS14 |
| weekly/raiden | 18 | — | WR01、WR02、WR03、WR04、WR05、WR05.triple、WR06、WR07、WR09、WR10、WR11、WR11.sweep、WR12、WR13、WR14、WR15、WR16、WR17 |
| weekly/shouki | 15 | — | WN01、WN02、WN03、WN04、WN05、WN07、WN08、WN09、WN10、WN11、WN12、WN13、WN14、WN16、WN17 |
| weekly/apep | 18 | — | WP01、WP01_PRIME、WP02、WP02_SHORT、WP03、WP04、WP05、WP07、WP07_RANGED、WP09、WP11、WP12、WP13、WP14、WP15、WP16、WP17、WP18 |
| weekly/narwhal | 15 | — | WV01、WV02、WV03、WV04、WV04.constellation、WV05、WV07、WV08、WV09、WV10、WV12、WV12.jellyfish、WV12.vishap、WV14、WV15 |
| weekly/knave | 16 | — | WK01、WK02、WK03、WK04、WK05、WK06、WK07、WK10、WK11、WK12、WK13、WK14、WK15、WK16、WK17、WK18 |
| weekly/primal_fire | 17 | — | WG01、WG02、WG03、WG04、WG05、WG06、WG07、WG08、WG09、WG10、WG11、WG12、WG13、WG14、WG15、WG16、WG17 |
| weekly/game_before_gate | 20 | — | WT01、WT02、WT03、WT04、WT05、WT06、WT07、WT08、WT09、WT10、WT11、WT12、WT13、WT14、WT15、WT16、WT17、WT18、WT19、WT20 |
| weekly/false_moon | 18 | WM01、WM02、WM03、WM04、WM05、WM06、WM07、WM08 | WM09、WM10、WM11、WM12、WM13、WM14、WM15、WM16、WM17、WM18 |
| weekly/heretic | 20 | WH02、WH03、WH04、WH05、WH06、WH07、WH08、WH09、WH11、WH12、WH15、WH16、WH17、WH18 | WH01、WH10、WH13、WH14、WH19、WH20 |
| stygian/farka | 7 | FK01、FK02、FK03、FK04、FK05、FK06、FK07 | — |
| stygian/beidou | 5 | — | baited、overhead、quiet、sweep、wake |
| stygian/wanderer | 6 | — | WD01、WD02、WD03、WD04、WD05、WD06 |
| stygian/capitano | 9 | CP01、CP02、CP03、CP04、CP05、CP06、CP07、CP08、CP09 | — |
| stygian/xbalanque | 8 | XB01、XB02、XB03、XB04、XB05、XB06、XB07、XB08 | — |
| stygian/rerir | 13 | — | RR01、RR02、RR03、RR04、RR05、RR06、RR07、RR08、RR09、RR10、RR11、RR12、RR13 |
| stygian/ronova | 12 | RN04、RN05、RN07、RN11 | RN01、RN02、RN03、RN06、RN08、RN09、RN10、RN12 |

## 2026-12-10の大技・入力試験

反応15・24コマと追加入力遅延0・15・30コマを組み合わせ、ソロの固定開始から通常入力で計測した。いずれも60 Hz。開始時に指定の大技を選んだ後は、キャラクターの位置やHPを直接書き換えずに再生した。

| 対象 | 入力の基準と操作 | 結果と対照 |
|---|---|---|
| アペプ WP12・WP17 | 防衛中の爆発は位置固定36から走る。余波はドーム開放60から歩き、上段からは降下。 | 爆発は6/6回避、停止で140→112。装置は全ケースで被弾。余波4波は地上・上段各6/6防御、停止は140→14。[ログ](apep-emergency-inputs.json) |
| 呑星の鯨 WV05・WV07・WV11 | 目または核が現れる60コマから通常攻撃。 | 目・核とも6/6中断。停止時は目の反撃で140→113。核の受付失敗時はWV12へ移行した。呑み込みの96コマ目に腹中へ移る間、全コマHP一定。[ログ](narwhal-interrupt-inputs.json) |
| 正機の神 WN15→WN16 | 装置が出る60コマから歩行、通常攻撃、端末起動、照準確定。 | 6/6で装置4基を破壊し、698〜737コマで確定してボスがダウン。停止時に期限が切れると140→68。[ログ](shouki-terminal-inputs.json) |
| レリル RR09・RR13 | 採取可能になる120コマから歩行、中央の灯りへ長押しジャンプ、床へ降下。 | 左右の経路各6/6で3個回収し、1008コマの最終衝撃を防いだ。道中も無傷は各2/6。停止時の最終衝撃は140→84。[ログ](rerir-trial-inputs.json) |

トワリンのWD06（28ダメージ）は60コマの足場固定を見て別の足場へ向かうと、6条件すべてで巨大風弾を回避した。WD01（24ダメージ）の低空急襲は42コマで固定される。同じ中央位置から足場の縁で跳ぶと1/6、入力が届いた時点で早めに長押しジャンプすると3/6が無傷。無操作の対照はそれぞれ140→112、140→116だった。[入力ごとの位置とHP](dvalin-platform-inputs.json)

タルタリヤのWC05は着地地点固定72から歩き6/6。WC10は落下地点固定84から動くと3/6、先に表示される左の金灯の案内に反応すると6/6で無傷だった。早く動いた条件のうち1件は追尾中に解除し、残る5件は固定地点から移動した。両技の無操作対照は140→114。[解除・被弾ログ](childe-landing-inputs.json)

異端者WH13は結合点が出る60コマを基準に接近して通常攻撃し、通路が開いてから本体への通常攻撃で詠唱を24回減らした。6条件すべてでWH19のダウンへ移行したが、途中の攻撃でHPは140→58。失敗した場合のWH18は独立の開始状態でも調べた。警告95、最初の判定180。停止やジャンプでは125ダメージでHP15、通常回避を174コマに合わせると無傷。遅延を補正せず174に入力を送ると、遅延0だけ成功し、15・30では遅すぎる（2/6）。[詠唱と衝撃の個別ログ](heretic-verdict-inputs.json)

門前の対局WT17は、凍結操作を2回成立させてから誘導の合図にもう一度反応時間・遅延を適用した。6条件すべてでキングをクイーンに衝突させて無傷。凍結を開始しない場合は960コマで津波が当たり140→50。[凍結・誘導・被弾の記録](gate-tsunami-inputs.json)

蝕まれし源焔の主WG14では柱の出現60コマから3本に各6回の攻撃を加え、6条件すべてでWG15を阻止した。攻撃中に地面の波を2回受けるとHP88、波に合わせて跳ぶと6条件ともHP140。対照では柱を残して3波でHP62になり、続くWG15が1260コマ目に命中して戦闘不能になった。[破壊・被弾の記録](primal-catastrophe-inputs.json)

## 残る技の確認順

[23体・318件の危険度表](risk-ranking.json) には設定された技、分岐、資料にある状態を含む。強制戦闘不能、単発60以上、40以上、威力未確定の攻撃、残る通常攻撃・状態の順に並べた。同じ帯では実測した「予告から初撃まで」が短いものを先にした。未測定の予告には null を入れた。記載したダメージは通常の基礎値で、倍率やHP依存の継続ダメージは合算していない。資料に発動時刻だけがある場合は、予告を見てから動ける時間と区別している。

ロノヴァRN06・RN08は強制戦闘不能の直前までを超高難度で再生した。7開始位置×操作キャラ2人×6遅延で各84/84成功。影が見えてから1個ずつ別々に反応し、RN08では門の表示にも同じ反応・入力遅延を加えた。RN06の裁定708までの最小余裕315コマ、RN08の裁定840まで174コマ。[168件の入力経路と無操作対照](ronova-objective-latency.json)

偽月の擬影WM09・10の禁令はルールに従うと各6/6成功。意図的に違反した場合、罰の輪が出る420コマから歩くと各5/6、ジャンプ4/6、回避動作6/6。固定456まで待つと判定480まで24コマしかなく、歩行0/6・回避1/6。無操作はHP140→72。[禁令とWM12の結果](false-moon-sentence-inputs.json)

門前の対局WT16は通常の凍結操作2回で6/6中断した。停止時は720コマに90ダメージ。WT17の駒誘導が加わる前の変種として別に再生した。[WT16](gate-wt16-inputs.json)

異端者の模倣技WH15〜17は各41ダメージ。中央からWH15の弾が動いてから跳ぶと3/6、左右の固定帯の予告に合わせた練習済みのジャンプは6/6。WH16は地上で斬撃を避けても330コマの弾が残り、最初の予告から上段にのぼると6/6。WH17は地上の刃の外に歩くだけで6/6。[入力と被弾](heretic-mimic-inputs.json)

隊長CP04（42）とシュバランケXB06（44）は、それぞれ正面80pxの開始位置で背後へ抜けた。初めの表示で歩き始めると各5/6、方向固定まで待つとCP04は1/6、XB06は3/6だった。HP・技の間隔は変更していない。[時刻・位置・HP](stygian-frontal-inputs.json)
