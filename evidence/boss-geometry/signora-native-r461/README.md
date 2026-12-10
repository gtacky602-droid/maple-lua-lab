# MAPLE_R461の淑女の判定・表示・描画負荷

R461のGIL（SHA-256 `229c980c7f0b78c343a7d31ebd8bec1a3af1379d3983f08a6300bf0e94e0430c`）から読み戻したスクリプトへ個別の差分を適用した。原神への取り込み・実機操作は行っていない。

| 検査 | R461 | 候補 |
|---|---:|---:|
| 攻撃15種 × 左右、9,540フレーム、8px以内・時刻差0の合格数 | 0/30 | 30/30 |
| 全2,508命中フレームの不可視・表示余剰の最大距離 | [旧表示](baseline/geometry.json) | [双方0px](aligned/geometry.json) |
| 全15技の開始から終了まで、静止・右側スタート4,770フレームの前景最大 | 2,477/5,504 | 2,477/5,504 |
| 同じフレームの合成幅 | 640全件 | 640全件 |

[全描画フレームとHPの記録](results.json)の `compositor` は [tick,変更前,変更後]、各版は [合成幅,採用矩形数,640幅の矩形数]。単一フレームの増減は−2〜+253、同じ時刻のLua描画命令数は全件一致。前景の余裕は最小3,027。左右の開始位置×静止／54tick後に外側へ歩く4通りで、60試行・19,080フレームずつのHP・位置・判定矩形が前後で一致した。41試行で被弾を観測した。移動条件は再現用で、通常の通し戦闘や入力遅延試験の代用としていない。

R461固有の氷輪の歯・氷晶・火蝶の翼と回転を残した。投射体ごとに既存の小アクセント1命令を全判定の下地へ振り替える。氷柱と炎の柱は元の位置を保持。竜巻の予兆は移動予定範囲、攻撃中は実際の位置の半径45px、高さ111px。床・当たり判定・HP・時刻・同行AIには変更なし。元の `MapleView` では矩形の `opacity` を読まないため、淑女の下地に限り既存の `colorBlender` で背景へ合成する。

### 統合と再検

[installer](../../../native/signora-geometry.mjs) の `installSignoraGeometry(scripts)` は `MapleLogic010` の `modules["weekly-signora"]` 内と `MapleView` で個々のアンカーの出現回数を検査する。Webの `warnings` は収録側の `ao`、`bands` は `aK`、`box` は `aV`、描画の `rect` は `J` に対応する。収録側には独自の装飾があり、Web版ファイルの全置換は不要。

```powershell
$base='C:/Users/tacky/Documents/genshin/outputs/maple-native-r461-surveyor-reaction/work/MAPLE_R461/work/readback'
$overlay='work/signora-r461'
$env:PYTHONPATH='C:/Users/tacky/Documents/genshin/outputs/lua-limit-break-20261026-r1/work/python'
node native/signora-geometry.mjs $base $overlay
C:/Python314/python -X utf8 tools/audit_native_signora_pixels.py $base $base evidence/boss-geometry/signora-native-r461/baseline
C:/Python314/python -X utf8 tools/audit_native_signora_pixels.py $base $overlay evidence/boss-geometry/signora-native-r461/aligned
C:/Python314/python -X utf8 tools/audit_native_signora.py $base $overlay evidence/boss-geometry/signora-native-r461/results.json --stride 1
```

変更前の画素検査は終了コード1（既知の基準外）、変更後は0。前景・HP検査は実際のブート・ステップ・コンポジタを読み込む。画素検査には攻撃・描画命令採取用の記録処理をメモリ内でのみ挿入する。環境の残留床・気温・繭の判定はこの15技に含めていない。

| Lua | R461読戻しSHA-256 | 候補SHA-256 |
|---|---|---|
| MapleLogic010 | `574fe1b0bed3128d30288969bef7b9e435b88fd3ce5d708bb4943f7ee330f247` | `3ae4eea489a307d39637914fc952fdc06ef836cac2bd204d00375c9b17d728d5` |
| MapleView | `495848a25da9c349ee7f2e5ae51124167814edc531449d19d4190490fe5e19dc` | `94034a8c3038d48bd03b643fffd754522df61a7cdd2767f613b70ecdcf7b35ac` |
