"""Shared runtime inputs for the provisional 50-hour curve and versioned saves."""
import json
from pathlib import Path

CURVE_ID = 'maplesea-reference-v02'
MODEL_PATH = Path(__file__).resolve().parent / 'docs/balance/EXPERIENCE_MONSTER_QUEST_V02.json'
MODEL = json.loads(MODEL_PATH.read_text(encoding='utf8'))
BOSS_REWARD_DRAFT = json.loads(MODEL_PATH.with_name('BOSS_FARM_REWARDS_V01.json').read_text(encoding='utf8'))
BOSS_ARTIFACT_DRAFT = json.loads(MODEL_PATH.with_name('BOSS_ARTIFACT_DROPS_V01.json').read_text(encoding='utf8'))
STYGIAN_MODE_IDS = ('normal', 'hard', 'master', 'extreme')
WEEKLY_MODE_IDS = ('entry', 'standard', 'advanced', 'expert')
CAP = MODEL['cap']
LEVELS = MODEL['levels']
CAP_EXP = MODEL['reference_total_exp_to_cap']
MAX_SAVED_EXP = 2**53 - 1

spent = 0
for level, row in enumerate(LEVELS, 1):
    if (row['level'] != level or row['maple_reference_total_exp_to_reach'] != spent
            or row['normal_enemy_base_exp'] < 1
            or (row['required_exp_to_next'] > 0) != (level < CAP)):
        raise ValueError(f'Inconsistent EXP design row at level {level}')
    spent += row['required_exp_to_next']
if len(LEVELS) != CAP or spent != CAP_EXP or LEVELS[-1]['required_exp_to_next'] != 0:
    raise ValueError('Inconsistent EXP cap in design table')

RUNTIME_EXP = {
    'curve': CURVE_ID,
    'cap': CAP,
    'levels': LEVELS,
    'gap': MODEL['design']['level_gap_factors_draft'],
    'roles': MODEL['design']['role_multipliers_draft'],
    'legacyBossExp': 10,
    'trainingQuestExp': 500,
}

QUEST_EXP_VERSION = 'monster-quest-v02'
QUEST_REPORT_EXP = {}
CHAPTER_CLEAR_EXP = {}
for reward in MODEL['quest_rewards']:
    kind = reward['grant_type']
    key, amount = reward['id'], reward['base_exp_first_clear']
    if kind == 'one_time_quest_reward':
        amounts = QUEST_REPORT_EXP
    elif kind == 'independent_first_clear_subreward':
        amounts = CHAPTER_CLEAR_EXP
    else:
        continue
    if key in amounts or type(amount) is not int or not 0 < amount <= MAX_SAVED_EXP:
        raise ValueError(f'Invalid fixed EXP reward for {key}')
    amounts[key] = amount


def resolve_story_exp(graph):
    for quest in graph['quests']:
        design_id = quest.get('designId')
        amount = QUEST_REPORT_EXP.get(design_id)
        if amount is not None:
            if quest.get('repeatable'):
                raise ValueError(f"First-report EXP applied to repeatable quest {quest['id']}")
            quest['xp'] = amount
            quest['xpVersion'] = QUEST_EXP_VERSION
        if 'chapterClearCount' in quest:
            threshold = quest['chapterClearCount']
            amount = CHAPTER_CLEAR_EXP.get(f'{design_id}:BOSS_FIRST')
            if (quest.get('repeatable') or type(threshold) is not int
                    or not 1 <= threshold <= quest['goal'] or amount is None):
                raise ValueError(f"Invalid chapter clear for {quest['id']}")
            battle_step = (quest['kind'] in ('kill', 'rail', 'contest') or
                           quest['kind'] == 'itinerary' and threshold <= len(quest['itinerary'])
                           and quest['itinerary'][threshold - 1]['kind'] == 'boss')
            if not battle_step:
                raise ValueError(f"Chapter clear is not a battle step for {quest['id']}")
            quest['chapterClearXp'] = amount
    return graph


def farm_reward_exp(level, tier):
    kills_per_minute = 50 if level < 100 else 55 if level < 140 else 60
    efficiency = BOSS_REWARD_DRAFT['formulas']['repeat_efficiency_at_reference_cycle']['exp']
    enemy_exp = LEVELS[level - 1]['normal_enemy_base_exp']
    basis = LEVELS[min(level, CAP - 1) - 1]['required_exp_to_next']
    xp = int(enemy_exp * kills_per_minute * tier['stable_cycle_minutes'] * efficiency + .5)
    first_xp = int(basis * tier['first_bonus_exp_percent_of_next_level'] + .5)
    return xp, first_xp, kills_per_minute


def farm_reward_mora(level, tier, kills_per_minute):
    """Repeat and first-clear Mora from BOSS_FARM_REWARDS_V01: round(10*L^1.3) per kill at the farm pace."""
    mora_per_minute = int(10 * level ** 1.3 + .5) * kills_per_minute
    return (int(mora_per_minute * tier['stable_cycle_minutes'] + .5),
            int(mora_per_minute * tier['first_bonus_mora_minutes'] + .5))


def boss_artifacts(tier):
    """Guaranteed artifact count and per-item rarity odds from BOSS_ARTIFACT_DROPS_V01."""
    odds = tier['rarity']
    if abs(odds['star3'] + odds['star4'] + odds['star5'] - 1) > 1e-9:
        raise ValueError(f"Artifact rarity odds do not sum to 1 for {tier['tier']}")
    return dict(count=tier['items'], star3=odds['star3'], star4=odds['star4'], star5=odds['star5'])


def resolve_stygian_exp(matches):
    """Apply the draft farm cadence (EXP, Mora, artifacts) at each encounter's current entry level."""
    tiers = dict(zip(STYGIAN_MODE_IDS, BOSS_REWARD_DRAFT['stygian_difficulties'], strict=True))
    drops = dict(zip(STYGIAN_MODE_IDS, BOSS_ARTIFACT_DRAFT['stygian'], strict=True))
    for spec in matches.values():
        for mode in spec['modes']:
            tier = tiers[mode['id']]
            mode['xp'], mode['firstXp'], pace = farm_reward_exp(mode['level'], tier)
            mode['mora'], mode['firstMora'] = farm_reward_mora(mode['level'], tier, pace)
            mode['artifacts'] = boss_artifacts(drops[mode['id']])
    return matches


def stygian_mode(match, mode_id):
    """Resolved rewards of one Stygian difficulty, for checks that compare a settlement."""
    matches = json.loads((Path(__file__).resolve().parent / 'content/stygian-matches.json').read_text(encoding='utf8'))
    return next(mode for mode in resolve_stygian_exp(matches['matches'])[match]['modes'] if mode['id'] == mode_id)


def first_clear_mora(match, mode_id):
    mode = stygian_mode(match, mode_id)
    return mode['mora'] + mode['firstMora']


def resolve_weekly_rewards(specs):
    for spec in specs:
        if spec.get('original'):
            continue
        modes = []
        for id, factor, tier, drop in zip(WEEKLY_MODE_IDS, (1.30, 1.00, .80, .62),
                                          BOSS_REWARD_DRAFT['weekly_difficulties'],
                                          BOSS_ARTIFACT_DRAFT['weekly'], strict=True):
            level = max(spec['level'], tier['enemy_level_proposal'])
            xp, first_xp, pace = farm_reward_exp(level, tier)
            mora, first_mora = farm_reward_mora(level, tier, pace)
            modes.append(dict(id=id, name=tier['difficulty'], level=level, attackFactor=factor,
                              xp=xp, firstXp=first_xp, mora=mora, firstMora=first_mora,
                              artifacts=boss_artifacts(drop)))
        spec['modes'] = modes
    return specs
