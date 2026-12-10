# 週ボス・幽境の計測用装備の入手先

旧計測は敵データに `expRole: normal` とレベルが明記された狩場だけを装備の入手先にしていた。最も低い敵がLv34だったため、推奨Lv20〜32の週ボス5体では、装備3段階すべてを自分より高レベルの敵から選んでいた。淑女のように推奨Lvが高くても、早期・現行・先行装備の入手先がすべて同じになることがあった。

新しい計測では、マップからレベルを受け継ぐ通常敵と、Luaが出現時に通常敵として登録するフィールド配置も使う。城門広場から地図のゲート判定を順にたどり、挑戦レベルで開いている経路と敵のレベルで候補を絞った。ボス会場や隠し地域を通る経路は候補から外した。到達経路は地図上の通行条件で照合した。ドロップ元ではLuaで該当の敵を出現させ、実際の抽選関数から、旅人とアンバーに装備した10個と同じ部位・レベル・レア度・セット・副能力が別々に出ることを確認した。試行数はドロップが決まった後の抽選回数で、入手時間は測定していない。[全23体×装備3段階の入手記録](gear-sources.json)

## 同じボスとシードで装備を替えた結果

全23体に新しい装備の入手条件を適用した計測も完了した。 [R473の414条件・2,070戦](../web-boss-calibration-r473/README.md)

標準R470を含むゲームで、各ボスにつき腕前3段階・装備3段階・ソロ／アンバー同行の18条件を使い、各条件で5組ずつ再生した。淑女では両方で紅蓮蛾を拾う経路を使った。敵のHP、攻撃力、戦闘開始位置は両方の計測で同じ。ゲーム内の勝利・敗北を数え、各試行の終了ティックと双方のHPを保存した。[ヘッドレスWeb 360戦](gear-source-battles.json)

| 対象 | 旧装備での勝利 | 入手先を照合した装備での勝利 | 勝利時の時間中央値 |
| --- | ---: | ---: | --- |
| トワリン Lv20 | 72/90 | 69/90 | 12.1秒 → 13.1秒 |
| 淑女 Lv44 | 84/90 | 84/90 | 13.85秒 → 14.55秒 |

トワリンの普通・現行装備で旅人の攻撃力は109から56になった。ソロは4/5勝から3/5勝、アンバー同行は両方5/5勝。淑女の普通・現行装備は旅人の攻撃力が109から99になり、ソロ・同行ともに両方5/5勝だった。各5戦のため、勝率の目標帯はさらに多くのシードで確かめる必要がある。

## 再実行

`audit_web_boss_gear_sources.py` の引数に検証記録の出力先を指定する。`measure_web_boss_combat.py` は既定で新しい入手先を使う。旧計測は `--legacy-gear-sources` を加える。各計測は別の出力先を指定する。

R471の予兆変更を比べる専用コマンド `measure_xbalanque_fight_profiles.py` は当時の装備を既定にする。新しい入手先で同じ反応時間と入力遅延を試すには `--field-gear-sources` を指定する。通常・極限、旧装備・新装備は別の試行として再開できる。[24組の再現確認](../boss-geometry/xbalanque-r471/gear-replay.json)

```powershell
python tools/audit_web_boss_gear_sources.py work/gear-sources.json
python tools/measure_web_boss_combat.py --boss boss-29010101 --boss boss-29050101 --arm-companion --read-mechanics --collect-moths --compact-frames --repeat-seeds 5 --port 0 --output work/gear-fields
python tools/measure_web_boss_combat.py --boss boss-29010101 --boss boss-29050101 --arm-companion --read-mechanics --collect-moths --compact-frames --repeat-seeds 5 --port 0 --legacy-gear-sources --output work/gear-legacy
```
