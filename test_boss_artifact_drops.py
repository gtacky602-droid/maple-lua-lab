"""Boss artifact odds, first-clear slot pick and save round trip (BOSS_ARTIFACT_DROPS_V01)."""
import json
import math

from experience import BOSS_ARTIFACT_DRAFT, CAP, LEVELS
from runtime import ROOT, native, runtime
from savegame import validate_save

lua, core = runtime()


def new_state():
    state = core.new(12)
    core.action(state, 'story_start')
    core.grantExp(state, LEVELS[CAP - 1]['maple_reference_total_exp_to_reach'], 'quest')
    return state


def odds_table(tier):
    rarity = tier['rarity']
    return lua.table(star3=rarity['star3'], star4=rarity['star4'], star5=rarity['star5'])


def clear_bag(state):
    state.inventory['items'] = lua.table()
    state.inventory.ground = lua.table()


# Per-item rarity frequencies match the design odds within 4 standard deviations.
state = new_state()
measured = {}
samples = 20000
for mode, tiers in (('weekly', BOSS_ARTIFACT_DRAFT['weekly']), ('stygian', BOSS_ARTIFACT_DRAFT['stygian'])):
    for tier in tiers:
        counts = {3: 0, 4: 0, 5: 0}
        for _ in range(samples // tier['items']):
            clear_bag(state)
            items, bonus = core.grantBossArtifacts(state, lua.table(
                count=tier['items'], odds=odds_table(tier), level=tier['lv']))
            assert bonus is None and len(items) == tier['items']
            for item in items.values():
                counts[item.rarity] += 1
                assert 1 <= item.slot <= 5 and abs(item.itemLv - min(220, tier['lv'] + 20)) <= 6
        total = sum(counts.values())
        for rank in (3, 4, 5):
            p = tier['rarity'][f'star{rank}']
            observed = counts[rank] / total
            sigma = math.sqrt(max(p * (1 - p), 1e-9) / total)
            assert abs(observed - p) <= 4 * sigma + 1e-12, (mode, tier['tier'], rank, observed, p)
        measured[f"{mode}:{tier['tier']}"] = dict(items=tier['items'], samples=total,
                                                  star5=round(counts[5] / total, 4), design=tier['rarity']['star5'])

# The first-clear item uses the picked slot; ★4 or better below Lv160, ★5 from Lv160.
entry, advanced = BOSS_ARTIFACT_DRAFT['weekly'][0], BOSS_ARTIFACT_DRAFT['weekly'][2]
for tier, floor in ((entry, 4), (advanced, 5)):
    for part in range(1, 6):
        for _ in range(200):
            clear_bag(state)
            items, bonus = core.grantBossArtifacts(state, lua.table(
                count=2, odds=odds_table(tier), level=tier['lv'], first=True, firstSlot=part))
            assert len(items) == 3 and bonus.first and bonus.chosen and bonus.slot == part
            assert bonus.rarity >= floor and items[3].slot == part
assert core.firstClearRarityFloor(12) == 4 and core.firstClearRarityFloor(159) == 4
assert core.firstClearRarityFloor(160) == 5

# Without a pick (native build): the traveler's first empty slot, else the weakest equipped one.
clear_bag(state)
assert core.defaultFirstClearSlot(state) == 1
for slot, rarity, level in ((1, 5, 200), (2, 5, 200), (3, 4, 100)):
    assert core.giveArtifact(state, slot, level, rarity)
    state.inventory['items'][len(state.inventory['items'])].owner = 1
assert core.defaultFirstClearSlot(state) == 4
for slot, rarity, level in ((4, 5, 200), (5, 5, 180)):
    assert core.giveArtifact(state, slot, level, rarity)
    state.inventory['items'][len(state.inventory['items'])].owner = 1
assert core.defaultFirstClearSlot(state) == 3
items, bonus = core.grantBossArtifacts(state, lua.table(count=0, odds=odds_table(entry), level=40, first=True))
assert bonus.slot == 3 and not bonus.chosen

# A full bag keeps every item in the town pickup list; the save validates and reloads.
state = new_state()
while len(state.inventory['items']) < 80:
    assert core.giveArtifact(state, 1, 30, 3)
items, bonus = core.grantBossArtifacts(state, lua.table(
    count=4, odds=odds_table(BOSS_ARTIFACT_DRAFT['stygian'][3]), level=200, itemLevel=200,
    setId='gladiator', first=True, firstSlot=5))
assert not any(item.bag for item in items.values()) and len(state.inventory.ground) == 5
saved = validate_save(native(core.checkpoint(state)))
reloaded = core.restore(lua.table_from(saved, recursive=True), 12)
assert len(reloaded.inventory.ground) == 5
assert all(drop.zone == 'town' and drop.item.setId == 'gladiator' and drop.item.itemLv == 200
           for drop in reloaded.inventory.ground.values())
assert reloaded.inventory.ground[5].item.slot == 5 and reloaded.inventory.ground[5].item.rarity == 5

(ROOT / 'evidence/boss-artifact-drops-lua.json').write_text(json.dumps(dict(
    rarity=measured, firstClearFloor={'below160': 4, 'from160': 5}, firstSlotChosen=True,
    nativeDefault='traveler empty slot, else lowest rarity/itemLv equipped', fullBagHeldInTown=True,
    saveRoundTrip=True), ensure_ascii=False, indent=2) + '\n', encoding='utf8')
print(len(measured), 'boss artifact odds tables, first-clear slot picks and the held bundle passed')
