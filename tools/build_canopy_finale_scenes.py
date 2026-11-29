"""Capture the observatory guardian and the stage machine from earned story routes."""
from argparse import ArgumentParser
import json
from pathlib import Path

from build_tunigi_bygone_scenes import record_guardian
from field_battle_scenes import ROOT, FieldBattleScenes, read
from runtime import runtime
from test_earned_fontaine_generator import CHAPTER, curtain_call
from test_earned_sumeru_canopy_drake import CANOPY, SKY, canopy, observatory
from test_earned_survey_itineraries import SurveyJourney

WORK=ROOT/'work/canopy-finale-scenes'


def write(file, data):
    (WORK/file).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', 'utf8')


def build(save_root):
    engine=runtime()
    scenes=FieldBattleScenes(WORK)
    specs={row['id']:row for row in read('content/field-boss-spawns.json')['fieldBosses']}
    rows={}

    def capture(trip, spec, direct, shelves=None):
        arena=spec['node']
        checkpoint=trip.snapshot()
        previous=trip.state
        try:
            trip.state=trip.core.restore(trip.lua.table_from(checkpoint, recursive=True), 12)
            view=trip.guide(arena)
            assert view['status']=='ready', view
            route=[trip.state.story.node, *(leg['id'] for leg in view['stops'])]
        finally:
            trip.state=previous
        assert route[-1]==arena
        write(arena+'-ready.json', checkpoint)
        if not trip.state.holdAllyFire:
            trip.act('hold_ally_fire')
        level=trip.state.progression.level
        trip.cross(arena)
        scenes.pose_directory='quest-packed/' if spec['controller']=='grandFinale' else 'field-boss-packed/'
        result=record_guardian(trip, spec, scenes)
        rows[arena]=dict(route=route,saveKey=arena,directScene=direct,playerLevel=level,
                         sourceSha256=trip.source,**result)
        if shelves:
            rows[arena]['entryShelves']=shelves
        print(spec['name'],len(scenes.views[arena]),'live scenes',route,flush=True)

    fungus=SurveyJourney((save_root/'earned-sumeru-opening-bosses/electro-regisvine-complete.json').resolve(), engine)
    levels=canopy(fungus)
    id='original-canopy-fungus'
    mushroom=observatory(fungus,fight_canopy=lambda trip: capture(trip,specs[id],'cf01-active-2',[[1460,391]]))
    assert fungus.state.story.quests[CANOPY].status=='complete' and fungus.state.story.quests[SKY].status=='complete'
    assert fungus.state.endgame.bosses[id].clears==1
    rows[specs[id]['node']].update(restoredClears=1,restoredReports=[CANOPY,SKY],progress={
        'canopy':levels,'observatory':mushroom,'itineraries':fungus.itineraries})

    machine=SurveyJourney((save_root/'earned-fontaine-seahorse/seahorse-complete.json').resolve(), engine)
    id='original-grand-finale'
    chapter=curtain_call(machine,fight_finale=lambda trip: capture(trip,specs[id],'gf02-travel'))
    assert machine.state.story.quests[CHAPTER].status=='complete' and machine.state.endgame.bosses[id].clears==1
    rows[specs[id]['node']].update(restoredClears=1,restoredReports=[CHAPTER],progress=chapter,
                                  payout='first-clear-and-quest-report')
    scenes.write()
    write('route.json',rows)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--save-root',type=Path,default=ROOT/'work')
    build(parser.parse_args().save_root)
