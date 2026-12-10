# MAPLE_R449収録Luaへの描画差分

標準版MAPLE_R449.gil（SHA-256はnative-sources.json）から取り出した3本のクライアントスクリプトに適用した。ゲームに入力は送っていない。ステージを書き出す側は `installBossGeometryVisibility(scripts)` を1回呼び、返された3つの名前で更新済みのソースを読み出す。

| 収録Lua | 対応するWeb関数 | 変更と保持した内容 |
| --- | --- | --- |
| MapleLogic009 | weekly-andrius.lua のline、wolf.observe | 収録版ではHが点線・Xが矩形・O.observeが描画・Vが範囲ダメージ。WA10は元々足元の点線と弧状の演出だけなので、上端、左右の支柱、3波を示す色を追加した。既存のwolfStrikeの弧は保持。実判定のクランプと3区間も厳密アンカーで検査する。 |
| MapleLogic012 | stygian-geometry.lua のG.drawShape | 収録名はG.drawShape、含有判定はk、矩形発行はj。幅4px×高さ6pxのサンプルを帯の高さ中央へ移し、端の半サンプルを含める。 |
| MapleLogic013 | stygian-ronova-view.lua のbattleCues | 収録名はH、描画関数d、桃色E。RN07だけ空と両端まで塗りを延ばす。上部は予告5%・判定時10%。安全門と床下の扱いはWeb版と同じ。 |

GILからの読み出し、3本のSHA-256、その他の収録スクリプトの同一性、アンカー欠損時に部分適用されないことを検査した。LF・CRLFのどちらも各アンカー1件だけを許可し、再適用はエラーになる。

**矩形と判定** はWA10・CP04・CP09・RN05・RN07・RN11の左右計3,598コマ。収録モジュールをホストの固定開始シーンで呼び出して比較した。`geometry.json` にコマ単位の面積・距離・予告区間がある。旧版は6/12、適用後は12/12ケースが閾値内。旧WA10の弧は装飾として計測から除外するため、旧版の判定36コマには閉じた危険範囲の表示がないと報告される。

**HP** は全てのロジック・データをR449の起動順でロードし、そこに収録されたWA10の設定値を使う。1コマ単位で計5地点×252コマのHPを比較し、全地点で修正前後のハッシュが一致した。足元中央と左右境界の身体が重なる2地点では108コマと168コマに12ダメージ。138コマの判定は既存の無敵時間に重なり、HPの減少はない。外側と高所は無傷。`packed-roar-hp.json` を参照。

```powershell
$stagePath='C:/Users/tacky/Documents/genshin/outputs/maple-native-r449-watchtower-sheet/MAPLE_R449.gil'
$sceneSaveModule='C:/Users/tacky/Documents/genshin/milimiliastra/projects/local-runtime-read-api-r6/workspace/upstream/miliastra-mcp/src/scene-save.mjs'
node tools/audit_native_boss_geometry.mjs $stagePath $sceneSaveModule work/native-geometry
$env:PYTHONPATH='C:/Users/tacky/Documents/genshin/outputs/lua-limit-break-20261026-r1/work/python'
C:/Python314/python -X utf8 tools/audit_boss_geometry.py --packed work/native-geometry/after --only WA10 CP04 CP09 RN05 RN07 RN11 --out work/native-geometry/check-after
C:/Python314/python -X utf8 tools/audit_boss_geometry.py --packed work/native-geometry/before --only WA10 CP04 CP09 RN05 RN07 RN11 --out work/native-geometry/check-before
C:/Python314/python -X utf8 tools/audit_packed_roar.py work/native-geometry/before work/native-geometry work/native-geometry/packed-roar-hp.json
```

標準版ビルダーでは、収録用Luaを入れた Map に native/boss-geometry-visibility.mjs の installBossGeometryVisibility(scripts) を1回適用してからステージを書き出す。対象モジュールは MapleLogic009・012・013。上記CLI単独では検証用のbefore/after Luaを書き出す。ステージファイルの書き出しと負荷 high の読み戻しは統合側が行う。
