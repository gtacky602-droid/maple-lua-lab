# MAPLE_R568_FULL_AVFX — Full Regional BGM, All-Skill/Enemy/Boss 2D SFX & 18 Official Miliastra UI VFX

## Summary
Built on top of `MAPLE_R566_POLISHED.gil` with 100% byte-identical archive quarantine protection (`archive-quarantine-0220.py`) and all 6,123 existing `MapleWorld` UI control IDs preserved (`idsKept: 6123 / 6123`).

### 1. All 29 Regions + Boss Battle Official BGM (`MAPLE_BGM_ROUTER`)
- Added isolated server signal `Maple_AudioBgm` and per-player server node graph `MAPLE_BGM_ROUTER` (`genshin-ts-v0.2.2`, `modifyPlayerBackgroundMusic` + `startPausePlayerBackgroundMusic`, fade-in/out + seamless loop using exact verified track durations).
- Mapped all 29 regions (26 distinct canonical Genshin tracks covering Mondstadt hub/field, Dornman Port, Dragonspine, Liyue, Chasm surface/underground, Chenyu Vale, Inazuma, Enkanomiya, Sumeru, Tunigi Hollow, Fontaine, Nostoi, Sea of Bygone Eras, Natlan, Resort, Ochkanatlan, Ancient Sacred Mountain, Nod-Krai, Nod-Krai Special, Frostmoon, Snezhnaya, Novokichev, Golden Apple Archipelago, Veluriyam Mirage, Simulanka, Temple of Space) plus Field Boss (`10044`) and Weekly/Stygian Boss (`10165`).

### 2. All 100 Skills, Weapons, Enemies & Bosses 2D SFX (`game.PlayAudio2D`)
- 21 curated SFX categories from the verified 1,718-track Miliastra SFX catalog:
  - Character weapons: Sword (`40314`/`40313`), Bow (`40027`), Polearm (`40275`), Claymore (`40305`), Elemental Catalyst (`40038`/`10034`/`40152`).
  - All 9 elements: Pyro (`40040`), Hydro (`10034`), Electro (`40038`/`40391`), Anemo (`40152`/`40250`), Cryo (`40048`/`40170`), Geo (`40034`/`40118`), Dendro (`40078`), Lunar/Star/Fusion (`40391`).
  - Combat & Bosses: Physical Hit (`40192`), Elemental Reaction (`40264`), Weakpoint Break (`40225`), Enemy Projectile (`40023`), Enemy Hurt (`20160`), Enemy Defeat (`40170`), Boss Phase Warning (`40225`), Boss Break/Defeat (`40250` + `50519`), Player Hurt (`40113`), Shield Absorb (`40322`).
  - Progression & UI: Jump (`30102`), Warp (`50545`), Quest (`50227`), Level Up (`50519`), Heal (`50609`), Artifact Drop (`50227`), UI Click (`40292`).

### 3. 18 Visually-Curated Official Miliastra `UIAnimationControl` VFX (embedded directly in `MapleWorld`)
Every asset was visually verified via official icon contact sheet before inclusion:
- `FxPhysHit` (`10001004`), `FxPyro` (`10006004`), `FxHydro` (`10010129`), `FxElectro` (`10003058`), `FxAnemo` (`10012130`), `FxCryo` (`10006008`), `FxGeo` (`10006014`), `FxDendro` (`10010118`), `FxLunar` (`10019029`), `FxReaction` (`10006011`), `FxEnemyCast` (`10011203`), `FxBossWarn` (`10017108`), `FxPlayerHurt` (`10001041`), `FxShield` (`10003235`), `FxBossBreak` (`10001027`), `FxWarp` (`10001263`), `FxLevelUp` (`10002002`), `FxHeal` (`10007020`).

### 4. Backlog Fix Integrated (P1 #4)
- Fixed Frostmoon child-page (`tier == 3`) missing from `atlasUi.here()` (`m.t==2 or m.t==3` and `g.tier==2 or g.tier==3`) so the current-location indicator works on all 12 Frostmoon child-page locations.

### 5. Verification Results
- `archive-quarantine-0220.py`: 100% byte-identical protected archive slices.
- `miliastra_container_doctor.py`: `valid: true`; `checkClientScripts`: `errors: 0`.
- `verify_r568_full_avfx.py`: PASS (`0/83` lazy boot, all 29 regions + weekly boss BGM, 18/18 VFX triggers, 21 SFX categories).
- `regressions.py field`: **50 / 50 field boss regressions PASSED** (exact return-arity `table.pack`/`table.unpack` verified).
- Live Genshin Impact solo playtest: imported cleanly as isolated slot, official Miliastra `UIAnimationControl` VFX confirmed rendering live on the 2D UI canvas, archive save (`進行の保存を受け付けました`) confirmed working.
