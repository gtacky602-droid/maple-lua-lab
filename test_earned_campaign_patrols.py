"""Complete outstanding ordinary patrol quests on an earned campaign save."""
from argparse import ArgumentParser
import json
from pathlib import Path

from runtime import runtime
from story_scope import suspended_stage_returns
from test_earned_branch_quests import graph, quests
from test_earned_survey_itineraries import SurveyJourney


def write(path, data):
    path.write_bytes((json.dumps(data, sort_keys=True, ensure_ascii=False) + '\n').encode('utf-8'))


def replay(source, directory):
    trip = SurveyJourney(source.resolve(), runtime(), select_traveler=True)
    initial = trip.snapshot()
    initial_reports = {id:record for id,record in initial['story']['quests'].items()
                       if record['status']=='complete'}
    suspended = suspended_stage_returns(graph)
    pending = [q for q in quests.values() if q['kind']=='kill' and not q.get('legacyOnly')
               and q['id'] not in initial_reports and q['hub'] not in suspended and q['target'] not in suspended]
    directory.mkdir(parents=True, exist_ok=True)
    for quest in pending:
        id, hub, target = quest['id'], quest['hub'], quest['target']
        trip.warp(hub)
        bag = trip.state.inventory
        if len(bag.ground) >= 8:
            spare = sorted((item for item in bag['items'].values() if item.owner==0 and not item.locked),
                           key=lambda item:(item.rarity,item.itemLv,item.id))
            needed = max(0, len(bag['items'])+len(bag.ground)-80)
            for item in spare[:needed]:
                trip.act('artifact_sell:'+str(item.id))
            trip.act('artifact_recover')
        assert trip.core.canAttack(trip.state), id
        trip.act('story_accept:'+id)
        state = trip.state.story.quests[id]
        assert state and state.status=='active', (id,trip.state.storyNotice)
        for _ in range(quest['goal']):
            before = state.count
            trip.travel(target)
            trip.act('auto')
            for _ in range(360):
                if state.count==quest['goal'] or trip.state.story.node!=target:
                    break
                trip.tick(15)
            if trip.state.auto:
                trip.act('auto')
            assert trip.state.story.node==target,(id,trip.state.story.node)
            assert state.count>before,(id,state.count,trip.state.storyNotice)
            trip.warp(hub)
            if state.count==quest['goal']:
                break
        assert state.count==quest['goal'],(id,state.count)
        trip.report(id)
        trip.restore()
        assert trip.state.returns==0
        print('reported',id,flush=True)
    final = trip.snapshot()
    assert all(final['story']['quests'][id]==record for id, record in initial_reports.items())
    assert all(final['story']['quests'][q['id']]['status']=='complete' for q in pending)
    for name,value in [('patrol-save',final),('patrol-proof',trip.proof())]:
        write(directory/(name+'.json'),value)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--from-save',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args()
    replay(args.from_save,args.output_dir)
