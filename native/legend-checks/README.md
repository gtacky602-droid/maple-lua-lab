# 地方伝説の収録版チェック（R551〜）

`native/legend-scenery.mjs` で会場の背景を入れた収録版を確かめるスクリプトです。収録版の作業フォルダ（`outputs/maple-native-rNNN-*`）にコピーして、そこで実行します。読み込みには、隣にある R394 / R393 / R382 の収録版フォルダの道具を使います。

- `scenery_fallback.py <stage dir> <stage> <out.json>`: 各ノードが今どの背景を描いているかを書き出します（build.mjs が、低い段の借り先を決めるのに使います）。
- `legend_fight.py <stage> <lab> <group>`: その地域の地方伝説について、次を確かめます。入口から入れること、背景、戦闘、勝利、記録、保存と復元。
- `scene_check.py <stage> <lab>`: 入れた背景が、main の `assets/MapleCodec.lua` と同じ画素に戻ることを確かめます。
