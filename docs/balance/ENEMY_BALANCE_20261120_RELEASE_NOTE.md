# 全敵バランス v2026-11-20 — 公開用反映記録

状態: **設計案 / 幻境実機未検証 / 戦闘Lua未変更**

## 対象
- 敵ID 1,063種類（登録敵1,039 + 幽境7 + Web固有17）
- 難易度・戦型別 1,126行
- 技・行動 3,903件（判定成分 4,091行）
- 対象ステータス：設定HP、合計HP、攻撃力、想定被ダメージ、通常EXP、2倍EXP、各技の倍率・判定・分岐・注記
- Lv上限200、旅人と仲間のLv/EXP共有、装備依存のATK成長、人数に応じたボスHPスケーリングなしを維持

## 育成目標
- Lv1→200 通常EXP 約50.02時間、通常敵・精鋭の討伐EXP×2時 約36.40時間（設計上の期待値）
- 固定クエスト/ボスEXPを単純2倍にはしない
- 討伐想定：通常敵約1.3秒、精鋭約10.7秒、フィールドボス約60秒、週ボス約267秒。実機では移動・演出・無敵時間が加わる

## データ所在
完全な設定値は ChatGPT Library の `/Milimiliastra/Maple_Enemy_Balance_20261120.xlsx` に保存済み。
JSON/CSVへの展開物は同日の会話添付 `Maple_Enemy_Balance_20261120.json`, `Maple_enemy_variants_20261120.csv`, `Maple_attack_components_20261120.csv`。
**注：このコミットはリリース記録であり、全件JSON/CSVをGitHubへコミットした状態ではない。**
公開サイトとゲーム本体の数値は別途インポート・公開が必要。

## データ利用規則
- 既存の敵ID、フィールド配置、ボス固有挙動を無断上書きしない
- 本作向け暫定技と既存固有技を区別し、すべて「未実機検証」を保持
- ボス複数形態HPを二重計上しない。多段攻撃は1判定と合計の両方を保持
- 本体のHP/DPS/EXP処理への変更には装備成長とLv帯別TTKの回帰試験を要求

作成日: 2026-11-20

## 2026-11-20 follow-up: import preparation
The user explicitly approved GitHub/Sites publication. The entire local attachment was revalidated: 1,126 enemy variant rows, 4,091 attack component rows, 200 level baseline rows, 1,063 unique enemy IDs. SHA-256 of the complete JSON attachment: `1b905a69de1549e61e326dc377eeb0103739261d5140c05a08278c6fd4cbc6a8`.

`tools/import_enemy_balance_20261120.py` is committed and validates these counts before writing to `content/balance/`. **Important: this repository does not yet contain the full JSON/CSV payload, and the live Sites publishing step remains outstanding.** The importer is a staging utility, not evidence that publication is complete.

## 2026-12-12 追記: 全件データをコミット
`tools/import_enemy_balance_20261120.py` で全件JSONを取り込み、次の2ファイルをコミットした。
- `content/balance/enemy-balance-20261120.json`（全件。SHA-256 `1b905a69de1549e61e326dc377eeb0103739261d5140c05a08278c6fd4cbc6a8`、元の添付と同一バイト）
- `content/balance/enemy-balance-20261120.manifest.json`（件数とSHA-256の記録）

件数: enemy_variants 1,126 / attack_components 4,091 / level_baselines 200 / progression 12、敵ID 1,063種類。
上の「全件JSON/CSVをGitHubへコミットした状態ではない」は、この追記の時点で解消した（CSVは同じ内容なのでコミットしていない）。
状態は変わらず**設計案 / 幻境実機未検証 / 戦闘Lua未変更**。ネイティブGIL（MAPLE_R555時点）とSitesにはまだ反映していない。

## 2026-12-12 追記: B案（プレイヤー成長を表に合わせる）
[PLAYER_GROWTH_OPTION_B_20261212.md](PLAYER_GROWTH_OPTION_B_20261212.md) にプレイヤー曲線、討伐時間の表、ラボへの反映（`runtime(table_balance=True)`、選んだときだけ有効）を記録した。状態は**ラボ計算のみ / 幻境実機未検証**。
