"""Swim the nine Fontaine legend routes from an earned Lv100 checkpoint."""
from argparse import ArgumentParser
import json
from pathlib import Path

from experience import LEVELS, RUNTIME_EXP
from runtime import ROOT, native, runtime
from test_earned_nod_legend_phases import packed_scene
from test_earned_survey_itineraries import SurveyJourney, quests


HUB = 'fontaine-hub'
TOWER_QUEST = 'fon-morte-sluice-survey'
TOWER_BOSS = 'legend-fontaine_chassanion'
GATE_QUESTS = {
    'legend-fontaine_iron_viscount': 'fon-beryl-thermal-vents',
    'legend-fontaine_mageblade_corrouge': 'fon-erinnyes-root-water-survey',
}


def report_route(trip, quest):
    trip.warp(HUB)
    current = trip.state.story.quests[quest]
    if current and current.status == 'complete':
        return
    if not current:
        trip.act('story_accept:' + quest)
    for number, mark in enumerate(quests[quest]['itinerary'], 1):
        if trip.state.story.quests[quest].count >= number:
            continue
        trip.travel(mark['node'])
        if mark['kind'] != 'arrive':
            trip.mark(quest, number)
        assert trip.state.story.quests[quest].count == number
    trip.warp(HUB)
    trip.report(quest)


def swim_fight(trip, slot, spec, *, observe_rotation, observe=None):
    state, hero, boss = trip.state, trip.actor, slot.enemy
    start = state.t
    seen, events, hint_kinds = set(), {}, set()
    skill = spec['swimPlayer']
    require = ('swim_bubble_impact' if 'reflect' in skill else
               'swim_sonar_reveal' if 'sonar' in skill else
               'swim_guard_catch' if 'counter' in skill else
               'simultaneous' if spec.get('partner') else 'dash' if spec.get('dashArena') else None)
    first_scene = None
    rotation_finished = False
    controls = {(x,y,attack):trip.lua.table(left=x<0,right=x>0,up=y<0,down=y>0,attack=attack)
                for x in (-1,0,1) for y in (-1,0,1) for attack in (False,True)}
    bounds = state.storySwimming.top, state.storySwimming.bottom
    for _ in range(60 * 170):
        if slot.phase == 'cleared':
            break
        tick_seq = state.seq
        cast = slot.cast
        if cast and observe:
            observe(trip, slot, cast)
        if not cast and len(seen) == len(spec['moves']):
            rotation_finished = True
        dx = boss.x - hero.x
        goal_y = boss.y + 28
        mx = (1 if dx>0 else -1) if abs(dx)>156 or abs(dx)>20 and dx*hero.dir<0 else 0
        if cast:
            if cast.move.id not in seen:
                seen.add(cast.move.id)
                if first_scene is None:
                    first_scene = packed_scene(trip)
            reflect = skill.get('reflect')
            sonar = skill.get('sonar')
            counter = skill.get('counter')
            if reflect:
                returnable = [w for w in cast.strikes.values() if w.reflectable and not w.reflection and
                              (w.setAt or w.first)<=cast.tick<(w.first if w.setAt else w.after)]
                if returnable:
                    target = min(returnable,key=lambda w:abs(w.x-hero.x)+abs(w.y+28-hero.y))
                    view = trip.frame().storySwimCombat.reflect
                    assert view.remaining > 0
                    if view.hint:
                        hint_kinds.add(view.hint)
                    if view.ready and view.cooldown <= 0:
                        trip.act('skill1')
                    else:
                        forward = (target.x-hero.x)*hero.dir
                        if forward < -12 or forward > reflect['range']:
                            mx = -1 if target.x<hero.x else 1
                        goal_y = target.y + 28
            if sonar and boss.underground:
                view = trip.frame().storySwimCombat.sonar
                if view.hint:
                    hint_kinds.add(view.hint)
                assert view.hidden and bool(view.ready) != bool(view.hint)
                if view.ready and view.cooldown <= 0:
                    trip.act('skill1')
            guardable = counter and next((w for w in cast.strikes.values() if w.catchable and
                                          w.first-17<=cast.tick<w.after and not w.seen[hero.id]), None)
            if guardable and guardable.left-8<hero.x<guardable.right+8:
                goal_y = (guardable.top+guardable.bottom)/2 + 27
                if (hero.cd.swimGuard or 0)<=0:
                    trip.act('skill1')
            elif not cast.revealedUntil and not (reflect and returnable):
                hazards = [w for w in cast.strikes.values() if not w.reflection and not w.seen[hero.id]
                           and w.first-22<=cast.tick<w.after and w.left-12<hero.x<w.right+12]
                if hazards:
                    choices = [y for y in range(int(bounds[0])+3,int(bounds[1])-2,5)
                               if all(y<w.top-9 or y>w.bottom+60 for w in hazards)]
                    if choices:
                        goal_y = min(choices,key=lambda y:abs(y-hero.y)+.3*abs(y-goal_y))
            if boss.waterGuard:
                events['guarded'] = True
            if any(w.dash and w.activeLeft and w.owner.x!=w.origin for w in cast.strikes.values()):
                events['dash'] = True
            if cast.simultaneous and cast.tick == cast.strikes[1].first:
                events['simultaneous'] = True
        full_rotation = rotation_finished if observe else len(seen)==len(spec['moves'])
        can_attack = (not observe_rotation or full_rotation) and (
            require is None or require in events)
        if 'counter' in skill and (hero.swimCounterUntil or 0)>state.t and not events.get('swim_counter'):
            can_attack = True
        dy = goal_y - hero.y
        my = (1 if dy>0 else -1) if abs(dy)>6 else 0
        attack = can_attack and not boss.underground and abs(dx)<skill['range']-28 and dx*hero.dir>=-8
        trip.tick(1,controls[mx,my,attack])
        if state.seq != tick_seq:
            for e in reversed(list(state.events.values())):
                if e.seq <= tick_seq:
                    break
                if e.kind in ('swim_counter','swim_guard_catch','swim_sonar_reveal','swim_bubble_impact'):
                    events[e.kind] = events.get(e.kind, 0)+1
        assert hero.hp>0 and state.returns==0, (spec['id'], boss.hp, seen, events)
    assert slot.phase=='cleared', (spec['id'], boss.hp, seen, events)
    if observe_rotation:
        assert seen=={m['id'] for m in spec['moves']}
    if 'counter' in skill:
        assert events.get('swim_counter') and events.get('swim_guard_catch'), events
    if 'sonar' in skill:
        assert events.get('swim_sonar_reveal'), events
    if 'reflect' in skill:
        assert events.get('swim_bubble_impact'), events
    if spec.get('partner'):
        assert events.get('simultaneous')
    if spec.get('dashArena'):
        assert events.get('dash')
    return dict(moves=sorted(seen), mechanics=events, aimCorrections=sorted(hint_kinds),
                firstAttackDraws=first_scene, timeSeconds=round(state.t-start,2), hp=hero.hp)


def replay(source, engine, spec, output, *, entrance_observer=None, combat_observer=None):
    trip = SurveyJourney(source.resolve(),engine,select_traveler=True)
    assert trip.state.progression.level == 100 and trip.state.endgame.bosses[spec['id']] is None
    trip.warp(HUB)
    equipped = []
    # Reuse the flower and plume level caps from the previous earned Lv100 crossing.
    for slot, cap in ((1,60),(2,31)):
        items = (i for i in trip.state.inventory['items'].values()
                 if i.slot==slot and i.owner in (0,1) and i.itemLv<=cap)
        item = max(items,key=trip.core.artifactStats)
        trip.act(f'artifact_equip:{item.id}')
        assert item.owner == 1
        equipped.append(item.id)
    gear = dict(artifacts=equipped,attack=trip.actor.atk,maxHp=trip.actor.maxhp)
    prereq = GATE_QUESTS.get(spec['id'])
    if prereq:
        report_route(trip,prereq)
    result = []
    rounds = 2 if spec['id']==TOWER_BOSS else 1
    for round_index in range(rounds):
        if round_index:
            report_route(trip,TOWER_QUEST)
        guide = trip.guide(spec['node'])
        assert guide['status']=='ready'
        approach = trip.travel(guide['stops'][-1]['from'])
        if entrance_observer:
            entrance_observer(trip, guide, approach, round_index)
        if spec['id'] in (TOWER_BOSS,'legend-fontaine_fading_veteran'):
            (output/f"{spec['id']}-entrance-{round_index+1}.json").write_text(
                json.dumps(trip.snapshot(),ensure_ascii=False)+'\n','utf8')
        portal = trip.travel(spec['node'])[-1]
        assert trip.state.storySwimming
        state = trip.state
        slot = state.fieldSlots[spec['id']]
        before = trip.totals() + (state.mora,)
        record = swim_fight(trip, slot, spec, observe_rotation=round_index==0,
                            observe=combat_observer if round_index == 0 else None)
        experience = int(LEVELS[spec['level']-1]['normal_enemy_base_exp'] * RUNTIME_EXP['roles']['field_boss']+.5)
        assert trip.totals() == (before[0]+1,before[1]+experience,before[2])
        assert state.mora == before[3]+spec['mora']
        trip.cross(portal['from'])
        trip.warp(HUB)
        trip.restore()
        assert trip.state.endgame.bosses[spec['id']].clears==round_index+1
        if prereq or round_index:
            assert trip.state.story.quests[prereq or TOWER_QUEST].status=='complete'
        result.append(dict(entrance=portal['from'],rewardXp=experience,rewardMora=spec['mora'],
                           restoredClears=round_index+1,**record))
    if rounds==2:
        assert [r['entrance'] for r in result]==['fon-wp-55765','morte-tower-sluice']
    print(spec['name'], [(r['moves'],r['mechanics'],r['timeSeconds']) for r in result],flush=True)
    return dict(sourceSha256=trip.source,equipment=gear,reports=trip.reports,rounds=result)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--save',type=Path,default=ROOT/'work/fontaine-fresh-route/natlan-ready-save.json')
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--only',nargs='+',help='Filter by exact encounter ID')
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True,exist_ok=True)
    specs = [b for b in json.loads((ROOT/'content/field-boss-spawns.json').read_bytes())['fieldBosses']
             if b['controller']=='waterLegend']
    engine = runtime()
    result = {b['id']:replay(args.save,engine,b,args.output_dir) for b in specs
              if not args.only or b['id'] in args.only}
    assert result and (not args.only or result.keys()==set(args.only))
    (args.output_dir/'water-legend-phases.json').write_text(
        json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8')
