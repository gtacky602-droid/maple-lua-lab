# R456収録Luaでの異端者の投射物照合

対象は MAPLE_R456.gil の MapleLogic012。WH02・03・09・15の最大8.944pxとWH16の7.81pxが、判定と同じ掃引矩形を描画した後は5技とも4pxになった。始端・終端のコマずれは0。4pxは足元判定の許容で、弾の進行方向にはみ出していた部分は描画範囲に収まった。[修正前のオーバーレイ](WH02-before.png)・[修正後](WH02-after.png)

5技×左右×7地点で、HP・被弾時刻と量・弾の移動・危険表示の描画命令数を全コマ比較した。70件が一致。合成負荷については、中央の通常ソロを固定開始として各技の全2,160コマをR456の `fitForeground` で別途比較した。前景上限5,504枠、幅640を両版とも全コマで維持。修正後の全技の最大は3,228枠、最小の余裕は2,276枠。同一コマの増加は最大3枠だった。これはステージの収録Luaをローカルで再生した記録。[収録元ハッシュと技別の上限](summary.json)・[70件の照合](hp-and-projectiles.json)

標準版ビルダーは読み戻したスクリプトの Map に `installHereticProjectileSweep(scripts)` を適用する。変更箇所は攻撃処理の掃引矩形と、その描画に使う矩形および縁取りの2か所。どちらの元コードも1回だけ一致する場合に適用し、後続の標準版に別の変更が入っていても巻き戻さずに合成できる。

```powershell
$readback='C:/Users/tacky/Documents/genshin/outputs/maple-native-r456-weekly-winds/work/MAPLE_R456/work/readback'
$overlay='work/heretic-r456-after'
$env:PYTHONPATH='C:/Users/tacky/Documents/genshin/outputs/lua-limit-break-20261026-r1/work/python'
node native/heretic-projectile-sweep.mjs $readback $overlay
C:/Python314/python -X utf8 tools/audit_boss_geometry.py --packed $readback --only WH02 WH03 WH09 WH15 WH16 --out work/heretic-native-before
C:/Python314/python -X utf8 tools/audit_boss_geometry.py --packed $overlay --packed-base $readback --only WH02 WH03 WH09 WH15 WH16 --out work/heretic-native-after
C:/Python314/python -X utf8 tools/compare_heretic_projectile_revisions.py --packed $readback --overlay $overlay --out work/heretic-r456-hp.json
C:/Python314/python -X utf8 tools/audit_native_heretic_foreground.py $readback $readback work/heretic-foreground-before.json
C:/Python314/python -X utf8 tools/audit_native_heretic_foreground.py $readback $overlay work/heretic-foreground-after.json
```

変更前の画素検査は規定8pxを超えた8ケースを検出して終了コード1となる。変更後は10/10で終了コード0。
