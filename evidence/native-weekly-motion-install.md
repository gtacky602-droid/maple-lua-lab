# WD03・WA10の収録Luaへの組み込み

`native/weekly-andrius-dvalin-motion.mjs` は受け取ったLua文字列を変換する。標準候補への書き出しは従来のビルダーが担当する。対象の関数定義や描画呼び出しが欠ける、複数ある、またはWA10の判定時刻がずれる場合はエラーで停止する。入力の改行をLFにしてから次の2モジュールへ適用する。

|収録モジュール|インストーラー|参照元|
|---|---|---|
|MapleLogic005|installWeeklyMotionArt|boss-art.lua|
|MapleLogic009|installWeeklyMotionControllers|weekly-andrius.lua、weekly-dvalin.lua|

R449の通常版GIL（SHA-256は結果JSON）と同梱モジュールを照合し、モック実行時だけ上記2ファイルを差し替えた。WD03の7時点、WA10の8時点を同一開始状態で比較した。各時点でHPと本体以外の描画命令 SHA-256 が一致した。吸気、放射、減衰は本体が変化し、開始前と復帰後は一致した。通常矩形と軽量矩形も同じ時点で実行し、各モードの命令数を記録した。これは書き出し前の検査で、実機の撮影は別途必要。[時点別の比較](staged-weekly-wd03-wa10.json)

再現には従来のR382/R393読み戻しテスト環境と、対象GILの読み戻し一式を使用する。次の引数は比較したGILと同じリビジョンにそろえる。

```powershell
node test_native_weekly_motion.mjs <既存のreadbackフォルダ> <新しい出力先>
python -X utf8 test_staged_weekly_motion.py <同じ標準候補.gil> <上で作った出力先> <比較JSON出力先>
```

WD03は既存の口元と着弾位置の間で首と翼を連動させる。WA10は収録済みの108・138・168tickに合わせて頭部とたてがみを反らす。両方とも資料由来の新規パーツは未収録。
