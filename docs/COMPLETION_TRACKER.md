# 星々の幻境 先行ベータ完成台帳

最初の完成目標は、新規プレイヤーが原神の星々の幻境でモンドのLv1から始め、璃月・稲妻を経てスメールのLv80まで遊べる状態。通常4地域、メイン12本、通常サブ20本、同行4人、章ボス4戦、成長・報酬・途中保存を対象とする。Web版の全地域・Lv200・全ボスの制作範囲は [全体指示](../WEB_FULL_BUILD_DIRECTIVE_20261117.md) に従う。

判定基準は [PRODUCTION_SCOPE.md の全体の受入条件1〜6](../PRODUCTION_SCOPE.md#全体の受入条件) と [WEB_FULL_BUILD_DIRECTIVE の完了基準](../WEB_FULL_BUILD_DIRECTIVE_20261117.md#6-定義する完了基準)。初回の作業順は下表の上から。各項目は小さくPRにし、mainに入れた差分を標準候補へ反映して高負荷で読み戻す。原神ソロで観測した項目には版名、到達条件、画面・動画・ログを記録する。

標準候補R468はR467を基に、隊長の氷剣二連・黒鋼三連の初撃を75コマにした。収録Luaで左右20・40・80pxからの歩行72件がすべて無傷、停止12件はすべて被弾。左右4ケース790コマで判定と表示の時間差0、最大距離は不可視側3.0px・表示側3.606px（許容8px）。フィールド50・週ボス16・通常敵7地点175コマの回帰を通した。原神ソロでの見え方と入力感は未確認。 [R468の読戻し記録](../evidence/native-capitano-close-r468.json)・[予兆、固定、初撃の画面合成](../evidence/boss-geometry/capitano-close/r468-native-compositor.png)

R469の幽境・放浪者は6技を左右・風標の成否で16ケース再生し、6,772コマで命中と攻撃着色が一致した。[R469の読み戻しと回帰](../evidence/boss-geometry/wanderer-r469.json)。

標準R471ではシュバランケの3技で初撃まで76・76・75コマを確保した。R470とR471の収録Luaで同じ入力を再生し、背後へ歩く回避は単発92/216→216/216、連係28/72→72/72。停止時は両版とも全48件で被弾した。Web通し624戦では極限の上手・先行装備が両版とも60/60勝で、目標20〜40%への調整は残る。原神ソロの見え方・遅延は未確認。 [収録Luaの判定と回帰](../evidence/native-xbalanque-warnings-r471.json)・[条件別の勝率と時間](../evidence/boss-geometry/xbalanque-r471/web-summary.json)

R472はR471を基に週ボス・タルタリヤ12技の攻撃表示を修正した。左右・条件分岐30ケース、8,652コマで攻撃範囲の着色差と時間差が0になった。WC04の近遠・左右696コマは表示幅640を維持。負荷「高」、57本のLua、フィールド50・週ボス16・通常敵7地点175コマを読み戻しで確認した。[R472の検証記録](../evidence/boss-geometry/childe-r472.json)・[WC04の比較画像](../evidence/boss-geometry/childe-r472-wc04.png)

標準R473で、測潮機関士の「振り子払い」「二連振り子」の初撃を48コマから87・90コマに延長した。表示から0.4秒で反応し入力が0.5秒遅れる場合も、振り子の中央を含む左右の開始地点から歩いて避けられる。歩行無傷76/216→216/216、通常回避180/216→216/216。停止36件は両版とも被弾。原神ソロは未確認。 [R473の収録Luaと回帰](../evidence/native-surveyor-pendulum-r473.json)・[予兆・移動開始・初撃の順に並べた画面](../evidence/boss-geometry/surveyor-pendulum/compositor.png)

R474はR473を基に、週ボス・召使16技の攻撃中の着色を命中範囲に合わせた。左右と分岐を含む36ケース、12,312コマで判定と攻撃色が一致。負荷「高」で57本を読み戻し、フィールド50・週ボス16・通常敵7地点175コマの回帰が通った。[R474の確認記録](../evidence/boss-geometry/knave-r474.json)・[WK03／10／18の比較画像](../evidence/boss-geometry/knave-r474-compositor.png)

標準R475の異端者は炎立方の散射と位相の二波の狙いを早く固定し、雷片を含む3技の発射時刻を維持した。6遅延×10開始位置で無傷の経路があった条件は168/180→180/180。最大遅延でも床45地点×3技すべてを回避できた。フィールド50・週ボス16・通常7地点175コマの回帰を通過。原神ソロは未確認。 [経路、実物のハッシュと回帰](../evidence/native-heretic-projectiles-r475.json)・[各技の予告と比較](../evidence/boss-geometry/heretic-first-projectiles/README.md)

標準R476では、測潮機関士の「左右の検査光」をマップ端で受けても歩いて内側へ逃げられる。23地点で入力遅延を変えて測り、歩行無傷95/138→138/138、通常回避120/138→138/138。中央と照準外の対照5件は停止したまま無傷、光の内側18件は停止時に被弾した。原神ソロは未確認。 [収録Luaと回帰](../evidence/native-surveyor-columns-r476.json)・[配置と各試行](../evidence/boss-geometry/surveyor-columns/README.md)

標準R477ではトワリンの広域ブレスの口元と着地点を緑で示す。予告から発生まで0.70秒。左右で0.40秒待ってから移動し、跳躍するとHP140を維持した。全323コマで描画幅640、発生中の輪郭の丸め差は両方向とも最大0.49画素。原神ソロの視認性・入力遅延は未確認。[収録Luaと回帰](../evidence/native-dvalin-breath-r477.json)・[変更前後の比較](../evidence/dvalin-breath-cue/README.md)

標準R479はWD03の着地点予測を1コマ目から表示し、固定は48・初撃は90コマ目。38地点×反応3段階×入力遅延3段階で、ソロの通常操作による無傷は315/342→342/342、うち284経路は攻撃範囲と重ならない。原神ソロの視認性と実操作は未確認。[反応・遅延の集計と比較画面](../evidence/dvalin-reaction/README.md)・[標準GIL読み戻しと回帰](../evidence/native-dvalin-forecast-r479.json)

標準R478では異端者の氷壁WH07を7コマ早く表示する。最大遅延でも初期の壁の内端から歩いて抜けられ、17地点×6遅延で無傷の経路は94/102→102/102。床93地点の追加検査でもすべてに回避経路があった。原神ソロは未確認。 [実物からの再生と回帰](../evidence/native-heretic-ice-walls-r478.json)・[予告と移動の比較](../evidence/boss-geometry/heretic-ice-walls/README.md)

標準R480で、若陀龍王WZ12雷の緑の「次の安全帯」をWeb版と同じタイミングで示す。3波の避難先を60・192・312コマ目に表示し、黄色の危険予告は120・240・360、橙の命中は180・300・420。最大入力遅延の床52地点で無傷の経路は18/52→52/52。氷を含む全2,529試行と回帰を照合した。原神ソロは未確認。 [安全帯と危険帯の比較](../evidence/boss-geometry/azhdaha-waves/README.md)・[R480の実物と回帰](../evidence/native-azhdaha-safe-lane-r480.json)

標準R481は、正機の神「双掌の雷震」の攻撃表示を腕の抑制と復帰に合わせた。10ケースで抑制中の空振り表示54コマが0になり、命中126コマの輪郭と判定が一致。位置・反応・遅延の126条件で無傷の経路を確認。週ボス・幽境の検査済みは134／297技。原神ソロ未確認。[実画像・予告と命中の時刻表](../evidence/boss-geometry/shouki-arm-web/README.md)・[R481読み戻しと回帰](../evidence/boss-geometry/shouki-r481.json)

| 状態 | 判定 |
| --- | --- |
| 完了 | その行の受入条件を対象版で達成し、根拠がある。 |
| 未完了 | 実装、ゲーム内への接続、または必要な素材・データが残っている。 |
| 実機未確認 | Web、Lua、または固定検証ステージの証拠がある。通常進行の原神でその行を通す確認が残っている。 |

## 基準版の確認済み範囲

| 基準 | 状態 | 確認範囲 |
| --- | --- | --- |
| R394の固定同行AI場面 | 完了 | 先行する高負荷の検証版で実機11場面を撮影。場面9は再撮影で燃焼前・中・後の補正0%・30%・0%を確認。 |

## 実装・検証の順序

| 順 | 分野 | 状態 | 現状と受入条件 | 根拠 |
| --- | --- | --- | --- | --- |
| 1 | 新規開始・モンドの入口 | 完了 | MAPLE_R395の原神ソロで城門広場Lv1、最初の配達依頼0/4、訓練からの復帰後も0/4を確認。 | [開始処理](../native/first-adventure.mjs) · [修正PR](https://github.com/gtacky602-droid/maple-lua-lab/pull/324) |
| 2a | 地図・依頼の移動権限 | 完了 | MAPLE_R396の原神ソロでV地図からのLv不足を確認。R421の原神ソロでQ依頼からLv1で璃月へ移動できないこと、Lv20でも未到達の璃月への移動をQとVの両方が拒否すること、Qで南の街道から訪問済みの城門広場に戻れることを確認。 | [移動処理](../native/travel-rules.mjs) · [R421の原神ソロと収録Lua](../evidence/native-quest-travel-r421.json) |
| 2b | 地域・地図・舟 | 完了 | モンド1→璃月20→稲妻40→スメール60、神像・地図・入口・舟を通常操作で往復。R396/R397の通常開始から城門広場↔南の街道を確認。R400で門の操作・通行条件の表示を確認し、固定開始の原神ソロ9場面でLv制限3件と3地域間の往復を確認。標準MAPLE_R421の新規Lv1からモンドを進め、Lv18では璃月の関門で拒否されることを確認。銘記の谷の戦闘でLv20に到達し、モンドの国境↔璃月の北の入口を往復して璃月港に到着。R426の璃月ソロはLv37で乗船不可。通常戦闘でLv40に到達し、璃月港↔稲妻・離島を往復。同じR426の通常戦闘でLv60に到達し、稲妻・城下の広場↔スメール・地域の入口を渡し舟で往復した。 | [Lv60の原神往復](../evidence/native-inazuma-sumeru-ferry-r426.json) · [モンド〜璃月の通常進行](../evidence/native-mondstadt-liyue-border-r421.json) · [Lv40の原神往復](../evidence/native-liyue-inazuma-ferry-r426.json) · [璃月の航路](../evidence/liyue-browser-journey-20261129.json) · [稲妻からスメール](../evidence/inazuma-browser-journey-20261129.json) · [スメール国境](../evidence/sumeru-border-routes-lua.json) · [原神の門案内](../native/portal-guidance.mjs) |
| 3 | 成長と保存 | 実機未確認 | MAPLE_R401でLv80上限を導入。R402の検証版で通常ソロを保存し、再入場で依頼3/4・EXP60.00%・HP98/140を復元。Lv80・装備・同行を含む9記録は収録Luaで検証。R414の原神ソロ再入場で綾華の編成・操作・WASD設定を復元。R420ではLv69の固定開始から原神の持ち物画面で旅人に時計Lv19、アンバーに羽Lv31を装備。一時データを選んで再入場し、装備先2件、EXP63.67%、HP151/151とWASDを確認。R421では璃月1本目の報告後に保存受理を表示。R425撮影後にR421を開き直したとき、一時データ一覧とデータ管理が空だった。R426の通常進行で、離れ小島で保存したLv57・EXP11.97%・HP162/162を同ステージへの再入場で復元した。再開場所は離島の波止場。Lv1→80の原神通しと、ステージ切替を挟む保存の復元を検証する。 | [原神ソロの保存・再開](../evidence/native-solo-save-r402-20261208.json) · [綾華の再入場](../evidence/native-party-reentry-r414.json) · [R420の聖遺物と実機復元](../evidence/native-artifact-reentry-r420.json) · [Lv57の同ステージ復元](../evidence/native-earned-save-r426.json) · [WebのLv80と復元](../evidence/sumeru-browser-journey-20261129.json) |
| 4 | メイン依頼12本 | 完了 | R405試作の収録Luaで新規Lv1→80、四地域各3本を受注・達成・報告。原神ソロで配達受注（R403）、鳥居の初手（R404）、灯籠の決勝と報告（R405）、璃月配達の全納品と報告（R407）、風向装置の誤答・正答（R408）を確認。標準MAPLE_R421の新規Lv1からモンド3本の通常受注・達成・報告を確認。R421から璃月1本目の報告まで到達。R426の璃月2本目用の開始状態から、商隊の捜索と大市の開催を通常操作で報告した。同じR426ソロで稲妻3本とスメール3本を通常操作で受注・達成・報告した。スメールでは葉橋、葉と羽根の操作盤、空の観測所の記録を確認した。 | [スメール3本の原神記録](../evidence/native-sumeru-main-r426.json) · [モンド3本の原神記録](../evidence/native-mondstadt-main-r421.json) · [収録Luaの12件](../evidence/packed-beta-main-r405-20261208.json) · [璃月の通常操作とボス外観](../evidence/native-liyue-main-and-keeper-r426.json) · [稲妻3本の原神記録](../evidence/native-inazuma-main-r426.json) · [設計台帳](quest-v1/MANIFEST.json) |
| 5 | 通常サブ依頼20本 | 完了 | 収録Luaで璃月の料理・施工・石板の選択と依頼進行を確認。R409の原神ソロで壁画の誤入力、やり直し、模型回収5/5を確認。原神ソロで茶屋の絵札と報告（R410）、藤の紫・扇の打ち上げと報告（R411）、ナヒーダの三つの発見の記録・報告・再閲覧（R412）を確認。MAPLE_R421の通常進行でモンドの5本を受注・達成・報告。R426の璃月ソロで「南十字の、ひと仕事」を受注し、荷物3個を回収して帰路の敵を倒し、港で報告。同じソロで料理、書籍回収、石板、近道の施工を報告し、璃月の通常サブ5本を確認。地上路から岩間の狩場へ到達した。稲妻の通常サブ5本を同じ原神ソロで受注・達成・報告した。案内絵図・花火・見回り・三番勝負・茶屋を確認。同じソロでスメールの5本を通常操作で受注・達成・報告した。案内と雨の迂回、キノコンと観測器、閲覧室の模型、三つの発見の絵地図、放浪者の観測を確認。 | [スメールの通常サブ5本](../evidence/native-sumeru-sides-join-r426.json) · [モンドの通常サブ5本](../evidence/native-mondstadt-sides-r421.json) · [北斗の加入と原神の操作](../evidence/native-beidou-join-r426.json) · [璃月の通常サブの原神記録](../evidence/native-liyue-sides-r426.json) · [収録Luaのメイン12件と通常サブ20件の報告](../evidence/packed-beta-quest-reports-r413.json) · [稲妻の通常サブ5本](../evidence/native-inazuma-sides-r426.json) · [全地域の通常サブ40本を含む試走](../evidence/standard-campaign-all-regional-sides-20261129.json) |
| 6 | 同行者4人 | 完了 | R414の原神ソロでアンバー・北斗・綾華・放浪者の拠点編成と操作交代を確認。収録Luaで未加入者への交代と技の制限、北斗の保存復元を確認。R394の固定11場面は加入後のAIを検証。MAPLE_R421の新規Lv1から配達の報告でアンバーが加入し、Fで操作交代を確認。R420でアンバーの装備復元を確認。R426の通常操作で璃月の加入依頼を報告し、北斗を編成してFで操作。R426の同じソロで綾華の案内絵図を完成して離島で報告し、編成とFでの操作を確認。同じ原神ソロで放浪者の観測依頼を8/8で報告し、同行に選び、Fで旅人と放浪者を交代して移動した。 | [放浪者の通常加入と操作](../evidence/native-sumeru-sides-join-r426.json) · [同行40技のWeb/Lua検査](../evidence/earned-companion-skill-audit-20261130.json) · [北斗の加入と原神の操作](../evidence/native-beidou-join-r426.json) · [綾華の加入・操作](../evidence/native-ayaka-join-r426.json) · [同行AI条件](../evidence/earned-companion-ai-conditions-20261208.json) |
| 7 | 章ボス4戦・再戦 | 実機未確認 | R415でスメール章ボスの初戦、観測所の記録、初回報告、近道での再戦と撃破を原神ソロで確認。予兆2種を撮影。R417の原神ソロでスメール再戦に64,914 EXP・507モラ・聖遺物1個の表示、EXP42.33%→64.27%と持ち物を確認。R416の収録Luaでモンドと璃月の現行依頼対象を倒し、初回報告と報酬の二重受取防止を確認。R419の原神ソロでモンド・璃月・稲妻の報告後の固定開始から再戦を起こし、報酬字幕とEXP上昇を確認。モンドは9 EXP・104モラ、璃月は179 EXP・132モラ。各周に聖遺物1個。標準MAPLE_R421の新規Lv1からモンドの見張り台の初戦（大親分HP45/45）、撃破と城門広場での報告を確認。R426の璃月クエスト用開始状態から通常入力で保管区画に入り、石切り場の番人を倒して港に報告した。R426の同じソロで稲妻の洞穴に入り、千化け大灯籠の初戦に勝ち、潮見の岬を経て離島で報告した。スメールでは大枝の護衛戦から通常導線で枝傘の大キノコンの初戦に入り、撃破から観測所の記録・報告まで確認した。固有戦闘の仕上げと再戦報酬の原神再入場後の復元が残る。R418の原神ソロで稲妻の初戦0/5→報告と、再戦3回のEXP増加、再戦報酬1,448 EXP・54モラ・聖遺物1個の表示を撮影。 | [スメール章ボスの撮影](../evidence/native-sumeru-chapter-r415.json) · [スメールの再戦報酬](../evidence/sumeru-chapter-replay-balance-r417.json) · [稲妻の再戦報酬](../evidence/inazuma-chapter-replay-balance-r418.json) · [R419の再戦報酬と実機証拠](../evidence/early-chapter-replay-balance-r419.json) · [モンド・璃月の収録Lua](../evidence/packed-early-chapter-battles-r416.json) · [地域別のバランス設計](quest-v1/SUMERU_PUBLIC_TEST_LV80_V01.md) · [璃月の通常操作とボス外観](../evidence/native-liyue-main-and-keeper-r426.json) · [稲妻初戦と報告](../evidence/native-inazuma-main-r426.json) · [スメール初戦と報告](../evidence/native-sumeru-main-r426.json) · [ボス台帳](../content/encounters.json) |
| 8 | ベータ内の寄り道・戻り道 | 完了 | R434の収録Luaで稲妻↔スメール、ガンダ丘・茸林の木橋、北岸の木橋の往復、未訪問拠点へのワープ拒否と訪問後の移動を確認。収録Luaで新規Lv1→80を通常4地域から通過。R426のLv72通常ソロで、北岸の木橋とガンダ丘・茸林の木橋を両端まで往復した。北岸の見晴らし台は未訪問時に地図移動を拒否され、徒歩で訪問した後は同じ地図の地点から移動できた。 | [R426の原神ソロ](../evidence/native-sumeru-detours-r426.json) · [R434収録Luaの寄り道とワープ](../evidence/packed-beta-detours-r434.json) · [地域・網羅の台帳](../content/coverage.json) |
| 9 | ボス外観の更新 | 未完了 | 資料34枚を確認済み。ボス設定24枚（既存の人型14枚・非人型6枚、章ボス4枚）、優先2の敵・案内役6枚（順5〜10）、優先4の追加素材4枚。R437の収録Luaでモンドと璃月の既存描画を保持し、稲妻の灯籠は全6段階、スメールの光は3画質で確認。週ボスはトワリンとアンドリアスの開戦姿勢と地図用の表示位置を照合し、資料にある約3倍の高さも比較した。章ボス4体のうち、スメールはR443で資料の側面と6姿勢を反映し、原神ソロで予兆・跳躍・接地を確認。稲妻はR444で資料の側面と6姿勢を反映し、原神ソロで外殻、分身の手がかり、決勝のひびとしっぽ、消灯を確認。R447で灯籠の縁と火袋、アンバーの軌跡、ボス名・HP・案内文の縁取りを調整して両地域を原神ソロで確認。璃月はR448で番人の側面と独立した肩灯籠を反映し、原神ソロで緑の灯籠と接地を確認。モンドはR449で資料の体と木盾、5姿勢を反映し、原神ソロで接地とHP45/45→29/45の表示を確認。R454で枝傘の色を整理し、原神ソロの待機で前景5,471→4,536、描画幅624→640を確認した。週ボスと幽境はR455で主要6技を左右3,598コマ照合し、先にアンドリアスの咆哮・隊長の斬撃・ロノヴァの帳の表示を調整した。R456はアンドリアスの咆哮とトワリンのブレスの動きを収録し、全574コマで幅640、前景の余裕を767枠と438枠確保した。R457で禍津御建鳴神命の巨大形態の腕と掌を5技で動かし、収録Luaの1,531コマで幅640と前景1,047枠以上の余裕を確認した。R458で正機の神の巨腕を追加し、腰の接地位置を保った。片腕と両腕の2技は収録Luaで全562コマ幅640、前景に548枠以上の余裕。異端者の投射5技はR459の収録Luaで命中判定と表示の端を照合し、左右10条件で4 px以内・時間差0を確認した。R460では若陀龍王の地脈吸収の動きを追加した。収録Luaの炎・雷・水・氷2,160コマで幅640、前景717枠以上を確保し、地震の判定とHP推移が一致した。R462でタルタリヤの水刃の近距離と前方の構えを描き分けた。収録Luaの左右4経路696コマで、幅640と前景3,771枠以上の余裕を確保した。R463の淑女15技は、収録Luaの左右30条件で判定と表示が0px・0コマの差になった。HPと判定は19,080コマで前後一致。R464のトワリンの巨大弾は3床と退避の4経路で1,196コマを再生した。最小描画幅は512から640になり、命中時のHP140→112と退避時のHP140が一致した。R465の源焔の四珠は330コマ全て幅640で、紫翼の発射と橙翼の追従を確認した。R466の焔剣の落断は2経路540コマで、橙翼の予告・振り下ろしと命中時のHPを照合した。R467は若陀龍王19技の床波・突進・飛ぶ鱗などを判定の位置と時刻に合わせた。原神ソロでの視認性と入力遅延は最終確認に残る。 | [頭身規格](../DESIGN_MAPLE_CHIBI_STYLE_GUIDE_V01.md) · [参照方針](../ART_REFERENCE_POLICY.md) · [資料34枚の一覧](../evidence/beta-art-sheets-20261210.json) · [ボス24枚の内容と照合結果](../evidence/boss-art-sheets-20261210.json) · [技ごとの比較状況](../evidence/boss-geometry/COVERAGE.md) · [R463の淑女と回帰](../evidence/boss-geometry/signora-r463.json) · [R464のトワリンと回帰](../evidence/native-dvalin-orb-r464.json) · [R465の源焔と回帰](../evidence/native-primal-wings-r465.json) · [R466の源焔と回帰](../evidence/native-primal-wings-r466.json) · [R467の若陀19技と回帰](../evidence/native-azhdaha-geometry-r467.json) · [R455収録Luaの比較](../evidence/boss-geometry/native-r455/results.json) · [R456咆哮・ブレスの描画検査](../evidence/native-weekly-wind-r456.json) · [R457の巨大形態と回帰](../evidence/native-raiden-motion-r457.json) · [R458の巨腕比較](../evidence/shouki-compact-cast-budget.md) · [R459の異端者の判定と描画](../evidence/boss-geometry/native-heretic-r459.json) · [R460の若陀龍王と回帰](../evidence/native-azhdaha-absorption-r460.json) · [R462のタルタリヤと回帰](../evidence/native-childe-wc04-r462.json) · [週ボス・幽境の技別資料](../evidence/weekly-stygian-move-art-audit.md) · [枝傘のR454軽量化](../evidence/canopy-protected-h48/README.md) · [大親分のR449原神ソロ](../evidence/chapter-watchtower-sheet-r449.json) · [番人のR448原神ソロ](../evidence/chapter-quarry-sheet-r448.json) · [章ボス表示のR447実機確認](../evidence/chapter-battle-readability-r447.json) · [千化け大灯籠のR444原神ソロ](../evidence/chapter-lantern-sheet-r444.json) · [枝傘の大キノコンのR443原神ソロ](../evidence/chapter-canopy-sheet-r443.json) · [R437の収録Lua検証](../evidence/packed-beta-campaign-r437.json) |
| 10 | 原神ベータの通し受入 | 実機未確認 | R437収録Luaで新規Lv1→80、メイン12本・通常サブ20本の各1回報告、同行4人を確認。Lv80到達後の通常敵で超過EXP2,309を獲得し、レベル上限と進行データの復元を確認。原神ソロでLv1→80、途中保存と再開、各章のボス再戦と報酬、操作・描画負荷を確認する。マルチ・通信・公開の検証はソロと別に記録する。 | [Lv80の受入条件](quest-v1/SUMERU_PUBLIC_TEST_LV80_V01.md) · [R437のLv80と復元](../evidence/packed-beta-campaign-r437.json) |

## 地域別の確認面

各地域のメイン3本・サブ5本は設計台帳を正本とし、実行IDと報告の根拠はWebの試走と原神の撮影に残す。Webの到着記録だけで地域・依頼・同行・章ボスの実機状態を変更しない。

| 地域 | メイン／通常サブ | 同行 | 章ボス | 状態 | 通常ルートの根拠 |
| --- | --- | --- | --- | --- | --- |
| モンド Lv1–19 | メイン3/3・サブ5/5確認 | アンバー加入確認 | 初戦・報告確認 | 実機未確認 | [通常ソロ](../evidence/native-mondstadt-main-r421.json) · [設計](quest-v1/regions/01_MONDSTADT.md) · [Web](../evidence/mondstadt-browser-journey-20261129.json) |
| 璃月 Lv20–39 | メイン3/3確認・サブ5/5確認 | 北斗加入確認 | 初戦・報告確認 | 実機未確認 | [璃月の通常操作とボス外観](../evidence/native-liyue-main-and-keeper-r426.json) · [北斗の加入と原神の操作](../evidence/native-beidou-join-r426.json) · [璃月の通常サブの原神記録](../evidence/native-liyue-sides-r426.json) · [設計](quest-v1/regions/02_LIYUE.md) · [Web](../evidence/liyue-browser-journey-20261129.json) |
| 稲妻 Lv40–59 | 3／5 | 綾華 | 1戦 | 実機未確認 | [メイン3本と章ボスの原神記録](../evidence/native-inazuma-main-r426.json) · [通常サブ5本](../evidence/native-inazuma-sides-r426.json) · [設計](quest-v1/regions/03_INAZUMA.md) · [Web](../evidence/inazuma-browser-journey-20261129.json) |
| スメール Lv60–80 | メイン3/3・サブ5/5確認 | 放浪者加入・操作確認 | 初戦・報告確認 | 実機未確認 | [サブ5本と放浪者の原神記録](../evidence/native-sumeru-sides-join-r426.json) · [メイン3本と章ボスの原神記録](../evidence/native-sumeru-main-r426.json) · [設計](quest-v1/regions/04_SUMERU.md) · [Web](../evidence/sumeru-browser-journey-20261129.json) |

標準MAPLE_R454の原神ソロはLv1・EXP0から開始し、同じ進行でモンドのメイン3件と街道の大親分、通常サブの「休憩するための大仕事」を報告した。街道脇の休憩所の茶でHP112/140→140/140、城門広場でサブ1の報告後はLv16・EXP99.16%。続く「返却箱の小さな逃亡者」は果樹道で本を回収し、城門広場で達成。報告後はLv17・EXP12.96%・HP140/140。「大当たりは、帰り道」は宝箱、床の崩落、下層の鉱石、旧道への抜け道を経て城門広場で報告した。Lv17・EXP58.88%・HP140/140。地下で上段を指す案内をR454の実機で確認。標準R470では、中央案内と近くのZ操作表示を直し、R469とR470の収録Luaで18条件ずつ照合した。案内修正後の実機は未確認。 [洞窟から報告までのR454実機](../evidence/native-r454-continuous-mondstadt-side3.json) [R470の案内修正と回帰](../evidence/native-cave-guidance-r470.json) [果樹道からリサへの報告まで](../evidence/native-r454-continuous-mondstadt-side2.json) [連続プレイの撮影記録](../evidence/native-r454-continuous-mondstadt-checkpoint.json)

続く「断罪の皇女と、夜の大怪鳥」は石段の風スライムを退けて幟を修繕し、Lv18・EXP3.42%で報告した。「風車の上まで、あと一跳び！」は屋根の目印3つ、上昇気流2つを通って展望台の目印を回収。城門広場で報告後、Lv18・EXP81.27%・HP140/140。同じR454でモンドのメイン3本、通常サブ5本、章ボス初戦を確認した。 [幟を直すまでの実機画面12枚](../evidence/native-r454-continuous-mondstadt-side4.json) [屋根巡回の実機画面12枚](../evidence/native-r454-continuous-mondstadt-side5.json)

璃月へ通じる国境ではLv18で「必要レベル20」と表示された。持ち物の★3の羽と時計を城門広場でアンバーに装備し、銘記の谷でLv20に到達。西の並木と神像、国境の道、璃月・北の入口を徒歩で通り、璃月・港の広場にLv20・EXP0.84%・HP162/162で到着した。 [装備とレベル上げの記録](../evidence/native-r454-continuous-valley-gear.json) [Lv20の到達から璃月港まで](../evidence/native-r454-continuous-liyue-crossing.json)

## ボス外観

参照フォルダはワークスペースの `outputs/maple-boss-art-chatgpt-20261208/sheets` 。約4頭身のSD設定資料は髪・衣装・装飾・姿勢の参照に使う。ゲームの表示高・頭身・足の接地線は各ボスの既存基準を照合し、当たり判定と戦闘数値の差分は描画変更と切り離して検査する。改稿ごとに同じ場面の修正前後を撮り、描画プロファイルごとの矩形数も記録する。

| 対象 | 資料 | ゲーム内の改稿 |
| --- | --- | --- |
| 人型14体 | 14枚確認済み | 未完了 |
| アンドリアス・トワリン・若陀龍王・アペプ・呑星の鯨・蝕まれし源焔の主 | 非人型6枚確認済み | 未完了 |
| モンド・街道の大親分 | モンド章の木盾の仕様 | R425で撃破後の1/1を確認。R449で資料の木盾と体を入れ、原神ソロで新しい盾と接地を確認。収録Luaで5姿勢、盾の損傷表示、接地Y480と最大HP45。 [R449の根拠](../evidence/chapter-watchtower-sheet-r449.json) [根拠](../evidence/watchtower-chapter-art-r425.json) |
| 稲妻・千化け大灯籠 | 優先1の横向き姿勢・灯籠の分解・予兆の資料を確認済み | R444の原神ソロで外殻46/46・分身の正誤・決勝28/28・消灯を確認。収録Luaで6姿勢と接地、戦闘状態、進行セーブの一致を確認した。 [根拠](../evidence/chapter-lantern-sheet-r444.json) |
| スメール・枝傘の大キノコン | 優先1の側面・6姿勢・予兆の資料 | R443の原神ソロで資料の傘と苔を使った描画、予兆・跳躍・接地を確認。収録Luaで接地Y=480、HP375、既存の戦闘状態を照合。 [根拠](../evidence/chapter-canopy-sheet-r443.json) |
| 璃月・石切り場の番人 | 優先1の側面・肩灯籠・6姿勢の資料 | R448の原神ソロで緑の肩灯籠2灯と接地、進行2/3を確認。橙の予告は収録Luaで検証した。 [R448の根拠](../evidence/chapter-quarry-sheet-r448.json) |

千化け大灯籠のh48c32候補は、復号した6姿勢で各1,200矩形になった。R454の診断版収録Luaで、枝傘と灯籠の12姿勢を左右・倍率・解像度を変えて計96条件比較し、輪郭IoU 1、接地差0を確認した。灯籠の火袋と輪郭の周囲2pxを追加保護した候補は、画面上の保護部位の色差を1条件あたり最大4pxに抑えた。枝傘は色差の基準内で2,503〜3,083矩形。比較用GILは6本すべて負荷high・Lua 57本を読み戻した。同じ長さの版名で揃えた対照（21,552,737バイト）から、枝傘と灯籠を合わせて通常候補は1,355バイト、灯籠の周囲2pxも保護した候補は1,395バイト減った。海蝕洞の影と光で灯籠の6姿勢を見比べると、外周延べ9,188画素の背景との色差は両案とも現行との差0.001以内だった。[洞穴での比較画像](../evidence/chapter-h48-gil/lantern-cave-idle-final.png) 灯籠の実機での見え方は未確認。 [比較用GILのサイズ・ハッシュと火袋の拡大](../evidence/chapter-h48-gil/README.md) [姿勢別の矩形数と差分画像](../evidence/chapter-h48-budget/README.md)

## 週ボス・幽境の操作検証

週ボス16体・幽境7体の技と分岐321件を一覧にした。うち61件は60 HzのLuaで反応15・24コマと追加の入力遅延0・15・30コマの6条件を試した。257件は入力未測定で、残る3件は状態と技の対応を確認する。基礎ダメージが40以上と確認できた21件は入力を測定済み。幽境は難度補正後のダメージも使い、未測定の大技から優先して確認する。 [測定済みの技と操作](../evidence/boss-geometry/COVERAGE.md) · [技別の危険度と未測定の一覧](../evidence/boss-geometry/risk-ranking.json)

R461で測潮機関士の測距パルスを6コマ延長した。収録Luaの最大遅延0.5秒＋反応0.4秒でも、床中央から通常回避が間に合うことを確認した。実機の入力感は最終確認に残る。 [R461の時間・範囲・回帰](../evidence/boss-geometry/surveyor-r461/summary.json)

## 受入条件1〜6の対応

| 条件 | 台帳で合格とする根拠 |
| --- | --- |
| 1. 出典・版と制作状態の追跡 | 地域とボスの一覧、確定した実行ID、版と証拠を記録。 [地域](../content/coverage.json) · [ボス](../content/encounters.json) |
| 2. 接続・復路 | 地域・地図・舟、寄り道・戻り道の行を実機で確認。 |
| 3. ボス固有戦闘 | 章ボス4戦・再戦とボス外観の行を対象バージョンで確認。 |
| 4. 依頼の実プレイ | メイン・サブの受注→達成→報告→報酬と加入を照合。 |
| 5. 育成・同行・保存 | Lv1→80、装備、技、同行、マクロ、保存復元、二重受取防止を検証。 |
| 6. 進行検査と残件の明示 | 通し受入の実機根拠、仮素材・仮数値・未完了・実機未確認を記録。 |
