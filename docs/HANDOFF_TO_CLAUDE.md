# Claudeへの引き継ぎ（2026-12-10）

標準版は **MAPLE_R523**。ファルカの交差斬りFK04の予告を早めた。原神は別の **MAPLE_R454** でLv1からの通し試験中。荒瀧の競技広場で入力を停止した。まずこの画面を観察する。[標準版と回帰 #503](https://github.com/gtacky602-droid/maple-lua-lab/pull/503)・[完成台帳](COMPLETION_TRACKER.md)

## 次にする3件

1. **週ボス・幽境の入力と難度。** 王狼は反応24＋入力遅延30コマでWA03が6/6戦の死因。ジャンプ入力が技102コマ目に届き、着地判定108には足元が22.58px届かなかった。歩行・通常回避・高台で無傷の経路を検証する。遅延0／15の主な死因はWA09。ファルカはR523のFK04を抜けた後のFK03と時間切れを確認する。[王狼の画面・入力](https://github.com/gtacky602-droid/maple-lua-lab/tree/09473649/evidence/p2-wolf-human-policy/landing-wa03)・[ファルカの入力比較](https://github.com/gtacky602-droid/maple-lua-lab/tree/09473649/evidence/p2-farka-visible-cue/all-keys)
2. **P2の途中計測を再開。** 測潮機関士はHP60,000、敵の与ダメージ倍率2.94→2.20の同一48組中20戦を保存。双杼織機はHP140,000、普通・標準装備の36戦中6戦を保存済み。どちらも完走済みのシードを再利用できる。週ボスの普通40〜60%・上手85%以上、勝利3〜6分、幽境の上手＋先行装備20〜30%を目安に、8分超はHPを下げて対照試験する。[測潮の条件](https://github.com/gtacky602-droid/maple-lua-lab/tree/09473649/evidence/p2-surveyor-reaction/damage220)・[双杼織機の条件](https://github.com/gtacky602-droid/maple-lua-lab/tree/09473649/evidence/p2-loom-overtime/visible-grid)
3. **空いている実機はR454の同一セーブで続行。** 稲妻メイン3/3・千化け大灯籠・通常サブ3/5を報告済み。綾華の加入・同行選択も確認。最後に数値が読めたのは **Lv53、EXP97.82%、HP140/140**。サブ4・一斗は1/4、旗集めの最後の撮影時は残り2秒、旅人1対一斗4。最終得点を観察し、的当て、応援競走、サブ5・平蔵、Lv60のスメール行きの船へ進む。実機の原画は `$g/outputs/maple-ongoing-beta-playtest/r454-beta-s3-reward.png` と `r454-beta-s4-flag-jump.png`。R523の各ボスの見た目・遅延は最終ソロ確認に残る。

## 1ラウンドの手順（PowerShell）

**作業場所。** 1件につき専用worktreeとPRを使う。メイン作業フォルダには別作業の変更がある。

```powershell
$g = 'C:/Users/tacky/Documents/genshin'
$repo = "$g/outputs/maple-lua-lab"
$name = 'claude-next-' + (Get-Date -Format yyyyMMdd-HHmmss)
$lab = "C:/Users/tacky/.codex/worktrees/$name/maple-lua-lab"
git -C $repo fetch origin main
git -C $repo worktree add -b "codex/$name" $lab origin/main
Set-Location $lab
```

**標準GIL。** 実動例は `$g/outputs/maple-native-r523-farka-cross/{build.mjs,regressions.py}`。下はR523を空の出力先に再現する例。次版では版名、基点GIL・受領書名、変更するLuaとインストール関数を新しいビルダーに合わせ、ソースをコミットしてそのSHAを渡す。R524の基点はR523。元のR523ビルダーはR522専用で、既存GILと受領書の上書きを拒否する。

```powershell
$src = "$g/outputs/maple-native-r523-farka-cross"
$out = "$g/outputs/$name"
New-Item -ItemType Directory -Path "$out/evidence","$out/work" -Force | Out-Null
Copy-Item "$src/build.mjs","$src/regressions.py" $out
node "$out/build.mjs" $lab fc8268b44ad8205f1ae832c05d5f328904200f66 "$g/outputs/maple-native-r522-andrius-wave/MAPLE_R522.gil"
if ($LASTEXITCODE) { throw 'GIL export failed' }
$env:PYTHONPATH = "$g/outputs/lua-limit-break-20261026-r1/work/python"
foreach ($suite in 'field','weekly','ordinary') {
    & C:/Python314/python.exe -X utf8 "$out/regressions.py" MAPLE_R523 $lab $suite
    if ($LASTEXITCODE) { throw "$suite regression failed" }
}
Get-FileHash "$out/MAPLE_R523.gil" -Algorithm SHA256
```

受領書の `loadTier=high`、57本の読み戻し、変更したスクリプト名を照合する。フィールド50・週ボス16・通常敵7地点175コマと個別の技検査を実施し、根拠と台帳を小さなPRでmainへ。完成済みR523のSHA-256は `69da25d53ec28a0c044eb49ddbb26fe85dd5b160cf181ef9580a57fa7ed87bb3`。[R523の技検査](../evidence/boss-geometry/farka-cross/README.md)

**MiliastraControlとゲーム操作。** 既定は `127.0.0.1:47831`。クライアントが `$g/local_tools/miliastra_control/runtime/control-token.txt` を読む。上書き先は環境変数 `MILIASTRA_CONTROL_TOKEN_FILE`。ブリッジの再起動後はクライアントを新規に起動する。トークンの中身は表示・転記しない。

```powershell
python "$g/milimiliastra/tools/miliastra_control_client.py" list_windows
$label = 'claude-observe-' + (Get-Date -Format yyyyMMdd-HHmmss)
python "$g/outputs/maple-p2-web-validation/beta-one-action.py" $label '現在地、競技結果、依頼数、HPとLvを読む' observe 0
```

ゲーム窓のPID・ハンドル・実行ファイル・寸法を照合する。上のヘルパーとR426の `evidence/native-solo/capture.py` は既存窓IDを固定している。IDが変わったら対象窓を取り直す。PNGと `-request.json` のSHAを結び、`milimiliastra.prepare_judgment_request` の結果を `judge_playtest_frames` に渡す。Responsesの `gpt-6-luna`、reasoning `none`。画面を確認してから同ヘルパーの `observe 0` を必要なキーと保持ミリ秒に変え、1操作ごとに新しい画面を判定する。前面エラーは5〜10秒空けて再取得し約10回まで。応答なしは復帰を待ち、終了・再起動しない。

**取り込みはR454の通しと別に行う。** セーブの継続を確保した区切りで、編集画面のセーブデータ管理 → ローカル一覧 →「セーブデータをインポート」で検証済みGILを選択。新しい版名のカードを開き、読込確認の版名を見て「OK」。ステージ設定で版名と負荷要求レベル「高（4000 / 4000）」を撮影する。「テストプレイ」→「直接アップロード」→プレイヤー1人→「ゲーム開始」。ロード後にフィールド名・Lv・HPを撮る。各画面の見本は `$g/outputs/maple-native-r426-liyue-journey/evidence/native-solo/02-r421-menu-grid.png` から `20-r426-arrival.png`。別版取り込み後に通し試験の一時データが一覧から消えた前例がある。

## PR #470の現在地

[ドラフトPR #470](https://github.com/gtacky602-droid/maple-lua-lab/pull/470) は `codex/p2-web-validation` の `09473649` にpush済み。実験用worktreeは `C:/Users/tacky/.codex/worktrees/maple-p2-web-validation/maple-lua-lab`、凍結ゲームは隣の `maple-p2-frozen-37dd/maple-lua-lab`。Solの提案は `maple-balance-sim/maple-lua-lab/docs/balance/simulation-beta-v1/proposed-values.json`。Web実験のPython依存は `$g/outputs/maple-native-r401-save-probe/work/python`。

P2の270条件・415戦は16勝399敗まで終端を確認。通常敵と章ボスは予測に近かったが、週ボス・幽境は入力方策で結果が大きく変わる。測潮の普通・HP60,000は入力遅延0／0.25／0.50秒で8/8、1/8、0/8勝。ファルカR523候補の全入力遅延試験はFK04被弾6→0。安全な端で止まる方策では最大遅延2/4勝で、独立シードでの確認が残る。P2の採用とセーブ互換の最終確認は保留。Solの予測、Web実測、収録Lua、原神ソロを区別し、ゲーム内の時間切れと計測打切りも分けて記録する。途中計測を再開するときは保存済み生ログと同じ出力先を使う。測潮の生ログは `$g/outputs/maple-p2-web-validation/surveyor-delayed/damage220-{regular,expert}`、双杼織機は実験worktreeの `evidence/p2-loom-overtime/visible-grid/140000`。
