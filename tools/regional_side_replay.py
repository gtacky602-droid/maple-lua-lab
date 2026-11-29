"""Play the omitted regional quests inside the earned campaign and record their Lua time."""
import json
import os

SIDE_REPLAY_ENV = 'MAPLE_CAMPAIGN_ALL_REGIONAL_SIDES'

REGIONAL_SIDES = {
    'mondstadt': ('mond-return-box-quest', 'mond-night-banner-quest'),
    'liyue': ('liyue-stone-marks',),
    'inazuma': ('ina-window-fireworks', 'ina-itto-three-games'),
    'sumeru': ('sum-fungus-visitors', 'sum-kaveh-model', 'sum-nahida-map'),
    'fontaine': ('fon-lyney-magic', 'fon-freminet-dive'),
    'natlan': ('natlan-xilonen-springs', 'natlan-iansan-self-test'),
    'nod': ('nod-moon-rumor', 'nod-moon-bloom'),
}


def all_regional_sides():
    return os.environ.get(SIDE_REPLAY_ENV) == '1'


def campaign_output_root(root):
    if not all_regional_sides():
        return root
    output = root / 'work' / 'campaign-all-regional-sides'
    (output / 'evidence').mkdir(parents=True, exist_ok=True)
    return output


def replay_regional_sides(root, region, lua, trail, next_region_level, *, output_root=None):
    if not all_regional_sides():
        return

    from test_earned_regional_quests import itto, reach, return_box, routes
    from test_earned_survey_itineraries import SurveyJourney, quests
    from test_earned_workshop_quests import kaveh, nahida, stonework
    from tools.waypoint_test import TrailWalk

    class CampaignJourney(SurveyJourney):
        def __init__(self):
            # Bind to the current Lua session so any damage, EXP and elapsed time carry forward.
            self.lua = lua
            self._advance = lua.eval('function(C,s,n,input) for _=1,n do C.step(s,1/60,input) end end')
            self.itineraries, self.reports = [], []
            TrailWalk.__init__(self, lua, trail.core, trail.state, trail.edges, trail.exits)

    trip = CampaignJourney()
    state = trip.state
    origin = state.story.node
    started = state.t
    initial = trip.snapshot()
    assert not state.auto and state.returns == 0
    records = []

    for quest in REGIONAL_SIDES[region]:
        data = quests[quest]
        base_level = state.progression.level
        assert data.get('level', 1) <= base_level < next_region_level, (quest, base_level)
        assert state.story.quests[quest] is None, quest
        step_started = state.t
        kills_before = state.kills
        visits_before = set(state.story.visited)
        reach(trip, data['hub'])
        trip.act('story_accept:' + quest)
        assert state.story.quests[quest] and state.story.quests[quest].status == 'active', (quest, state.storyNotice)

        if quest == 'mond-return-box-quest':
            return_box(trip, quest, reload=False)
        elif quest == 'ina-itto-three-games':
            itto(trip, quest, reload=False)
        elif quest == 'liyue-stone-marks':
            stonework(trip, quest, reload=False)
        elif quest == 'sum-kaveh-model':
            kaveh(trip, quest)
        elif quest == 'sum-nahida-map':
            nahida(trip, quest)
        else:
            routes[quest](trip, quest)

        assert state.story.quests[quest].count == data['goal'], (quest, state.storyNotice)
        reach(trip, data['hub'])
        trip.report(quest)
        assert state.returns == 0, quest
        records.append({
            **trip.reports[-1], 'designId': data['designId'], 'title': data['name'],
            'fromLevel': base_level, 'atReportLevel': state.progression.level,
            'seconds': round(state.t - step_started, 2),
            'kills': state.kills - kills_before,
            'newNodesVisited': sorted(set(state.story.visited) - visits_before),
        })
        print(f"{region} Lv{base_level}: {quest} reported in {records[-1]['seconds']:.2f}s", flush=True)

    returned = state.t
    reach(trip, origin)
    completed = trip.snapshot()
    resumed = trip.core.restore(lua.table_from(completed, recursive=True), 12)
    assert resumed.progression.total == state.progression.total
    assert all(completed['story']['quests'][qid] == value
               for qid, value in initial['story']['quests'].items() if value['status'] == 'complete')
    assert all(resumed.story.quests[row['quest']].status == 'complete'
               and resumed.story.quests[row['quest']].cycles == 1 for row in records)
    result = dict(region=region, quests=records, routeSeconds=round(state.t - started, 2),
                  returnSeconds=round(state.t-returned, 2), restoredReports=True, partyWipes=state.returns)
    output = (output_root or campaign_output_root(root)) / 'evidence' / f'{region}-regional-sides.json'
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
