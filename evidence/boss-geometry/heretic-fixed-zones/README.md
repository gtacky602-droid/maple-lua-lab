# 異端者の氷の輪と紫の柱

R479の収録Luaで、WH08とWH12の色付き予告が出たコマから反応15・24コマと入力遅延0・15・30コマを組み合わせた。予告の内側にいた場合は近い端から12px外へ移動する。通常回避では1コマ歩いて向きを合わせ、回避を1回押した。無操作の対照は同じ開始地点に置いた。

| 技 | 通常回避・20地点×6条件 | 歩行のみ | 無操作で被弾 | 最大遅延・床93地点で通常回避 | 同・歩行のみ | 同・無操作で被弾 |
|---|---:|---:|---:|---:|---:|---:|
| WH08 | 120/120 | 118/120 | 6/20 | 93/93 | 87/93 | 18/93 |
| WH12 | 120/120 | 118/120 | 7/20 | 93/93 | 91/93 | 24/93 |

通常回避と歩行の欄は無傷で終えた数。両技とも通常回避で全条件を通過した。収録Luaの1,078試行で確認し、原神ソロは未確認。

[6条件の入力と被弾](six.json)・[床93地点の入力と被弾](floor-grid.json)・[再現スクリプト](../../../tools/audit_heretic_fixed_zones.py)

再現には `MAPLE_R479.gil` (SHA-256 `e3d2e0abe8b92fe28a0f5a194d01e73270c5589281bba6d707c8eb8f10d49fbc`) を使用する。リポジトリのLua検査用Python環境で次を実行する。

```powershell
python tools/audit_heretic_fixed_zones.py six.json --packed $gil
python tools/audit_heretic_fixed_zones.py floor-grid.json --packed $gil --floor-grid
```
