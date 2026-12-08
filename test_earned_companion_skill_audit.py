"""Play all eight companions on authored fields using an earned campaign."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess
from threading import Thread

from runtime import ROOT, runtime
from server import Handler, LabServer
from test_earned_companion_defense import wait
from test_earned_daily_rollover import make_hunt_space
from test_earned_survey_itineraries import SurveyJourney
from test_earned_traveler_skill_audit import activate, configure, write


SOURCE = ROOT/'work/legend-campaign-tour/atlas-traversal/current-atlas-save.json'
STATION, FIELD = 'white-pass-station', 'dawn-crystal-field'
SHELTER, RIDGE, HARE = 'spine-shelter', 'spine-trace-ridge', 'original-rime-hare'
CATALOG = [row for row in json.loads((ROOT/'content/skill-catalog.json').read_bytes())['skills']
           if row['owner']!='traveler']
STARTERS = {item['bound']:item for item in json.loads((ROOT/'content/weapon-settings.json').read_bytes())['items']
            if item.get('bound') not in (None,'traveler')}
KEYS = ('normal','skill1','skill2','skill3','skill4')
AMBER_KEYS = ('normal','skill1','skill3','skill4','skill2')


def prepare(source, engine, owner, town=STATION):
    trip=SurveyJourney(source.resolve(),engine,select_traveler=True)
    trip.warp(town)
    gear=STARTERS[owner]
    assert trip.state.story.quests[gear['quest']].status=='complete'
    assert trip.core.canEquipWeapon(trip.state,owner,gear['id'])
    trip.act('story_select_joined:'+gear['quest'])
    assert trip.state.companion==owner and trip.frame().storyJoined[owner]
    make_hunt_space(trip)
    trip.act('hold_ally_fire')
    return trip


def press(trip, key):
    wait(trip,lambda: (trip.actor.cd[key] or 0)==0 and trip.actor.lock==0,1800)
    trip.act(key)
    assert trip.actor.lock>0, (trip.state.companion,key,trip.state.skillNotice)


def enter_field(trip):
    trip.warp(FIELD)
    target=min((enemy for enemy in trip.state.enemies.values() if enemy.hp>0 and enemy.y==480),
               key=lambda enemy:enemy.x)
    return target


def approach(trip,target):
    trip.approach(max(24,target.x-50),target.y,'実配置の敵')
    trip.tick(1,trip.inputs['right'])


def play_field_skill(source,engine,row):
    owner=row['owner']
    key=(AMBER_KEYS if owner=='amber' else KEYS)[int(row['id'].split('_')[1])]
    trip=prepare(source,engine,owner)
    configure(trip,['SK13','SK21'],['SK09'])
    target=enter_field(trip)
    if owner=='emilie' and key=='skill3':
        approach(trip,target)
        activate(trip,1)
        wait(trip,lambda: any(enemy.burning for enemy in trip.state.enemies.values()),180)
    trip.act('swap')
    assert trip.state.active==2
    if not (owner=='emilie' and key=='skill3'):
        approach(trip,target)
    if owner=='wanderer' and key=='skill2':
        trip.act('skill2')
        assert '浮遊中' in trip.state.skillNotice and not (trip.actor.cd.skill2 or 0)
        press(trip,'skill1')
        wait(trip,lambda: not trip.actor.ground and trip.actor.y<415)
    sequence=trip.state.seq
    press(trip,key)
    assert math.isclose(trip.actor.lock,row['action_lock_s'])
    assert trip.actor.cd[key]==row['cooldown_s']

    effect=None
    if row['id']=='beidou_4':
        assert trip.actor.thunderShield and trip.actor.thunderShield.hp>0
        effect={'shieldCapacity':trip.actor.thunderShield.hp}
    if row['id']=='wanderer_1':
        wait(trip,lambda: trip.actor.y<=382,40)
        effect={'floatingY':trip.actor.y,'seconds':trip.frame().companion.floatSeconds}
    if row['id']=='emilie_3':
        assert trip.actor.burnBoostUntil>trip.state.t
        assert any(enemy.burning for enemy in trip.state.enemies.values())
        effect={'boostSeconds':trip.frame().companion.burnBoostSeconds,'nearbyBurning':True}
    if row['id']=='kachina_3':
        assert trip.core.traversalRate(trip.state,trip.actor)==1.25
        effect={'climbMultiplier':1.25}
    if row['id']=='columbina_3':
        assert trip.frame().companion.moonMark>0
        effect={'markSeconds':trip.frame().companion.moonMark}
    if row['id']=='mitya_2':
        assert trip.state.stellarField
        effect={'fieldSeconds':trip.frame().stellarField.seconds}
    hits=[]
    if row['hit_count']:
        elapsed = row['first_hit_s']+(row['hit_count']-1)*row['hit_interval_s']
        for _ in range(math.ceil((elapsed+1)*60/15)):
            trip.tick(15)
            for event in trip.state.events.values():
                if event.seq>sequence and event.actor==2 and event.kind=='hit' and not event.reaction:
                    hits.append(event.target)
            sequence=trip.state.seq
        assert hits, row['id']
    else:
        assert effect, row['id']
    assert trip.state.returns==0 and trip.state.active==2
    return {'field':FIELD,'input':key,'hits':len(hits),'targets':len(set(hits)),
            'effect':effect}


def enter_hare(trip, shared_ai=False):
    trip.travel(RIDGE)
    if not shared_ai:
        trip.act('swap')
        assert trip.state.active==2
    trip.approach(728 if shared_ai else 792,480,'岩兎の予兆')
    actor=trip.state.actors[2]
    def impact_close():
        eta=trip.core.nextFieldImpact(trip.state,actor)
        return eta is not None and eta<=.4
    wait(trip,impact_close,900)
    first=trip.state.fieldSlots[HARE].cast
    assert first.move.id=='RH01'
    return first,actor,trip.core.nextFieldImpact(trip.state,actor)


def hare_defense(source,engine,owner,key=None):
    trip=prepare(source,engine,owner,town=SHELTER)
    first,actor,eta=enter_hare(trip,shared_ai=key is None)
    hp,seq=actor.hp,trip.state.seq
    if key is None:
        # Enable AI while the authored attack is in its evasion window.
        trip.act('hold_ally_fire')
        trip.tick(1)
        assert actor.cd.skill3 and actor.cd.skill3>9 and not (actor.cd.skill2 or 0)
    else:
        press(trip,key)
    wait(trip,lambda: first.tick>first.move.windup,150)
    loss=hp-actor.hp
    result={'field':RIDGE,'boss':HARE,'attack':first.move.id,
            'input':key or 'AI:skill3','landedDamage':loss,'secondsToImpact':round(eta,3)}
    if owner=='beidou' and key=='skill1':
        assert first.seen[2] and loss==0 and actor.counterCast is None
        wait(trip,lambda: any(event.seq>seq and event.actor==2 and event.kind=='hit'
                             for event in trip.state.events.values()),90)
        result['retaliationHit']=True
    if owner=='ayaka':
        assert first.seen[2] and loss==0
    if owner=='mitya':
        assert loss==0
    return result


def guard_baseline(source,engine,key):
    trip=prepare(source,engine,'beidou',town=SHELTER)
    first,actor,eta=enter_hare(trip)
    hp=actor.hp
    if key:
        press(trip,key)
    shield_hp=actor.thunderShield.hp if actor.thunderShield else 0
    wait(trip,lambda: first.tick>first.move.windup,150)
    assert first.seen[2]
    return {'field':RIDGE,'boss':HARE,'attack':first.move.id,
            'input':key,'landedDamage':hp-actor.hp,'secondsToImpact':round(eta,3),
            'shieldAbsorbed':shield_hp-(actor.thunderShield.hp if actor.thunderShield else 0)}


def heal_companion(source,engine):
    trip=prepare(source,engine,'beidou',town=SHELTER)
    configure(trip,['SK18'])
    first,actor,_=enter_hare(trip)
    hp=actor.hp
    wait(trip,lambda: first.tick>first.move.windup,150)
    assert actor.hp<hp
    hurt_hp=actor.hp
    wait(trip,lambda: trip.state.swap==0)
    trip.act('swap')
    assert trip.state.active==1 and abs(trip.actor.x-actor.x)<220
    activate(trip,1)
    wait(trip,lambda: actor.hp>hurt_hp,120)
    return {'field':RIDGE,'hpRecovered':actor.hp-hurt_hp,'afterOrdinaryDamage':hp-hurt_hp}


def climb_on_vine(source,engine):
    trip=prepare(source,engine,'kachina')
    configure(trip,['SK16'])
    trip.approach(330,480,'駅の登攀路')
    activate(trip,1)
    vine=next(p for p in trip.state.platforms.values() if p.structure=='vine')
    trip.act('swap')
    assert trip.state.active==2
    trip.approach(vine.x+vine.w/2,480,'蔦の根元')
    press(trip,'skill3')
    assert trip.core.traversalRate(trip.state,trip.actor)==1.25
    before=trip.actor.y
    trip.tick(1,trip.inputs['jump'])
    rise=before-trip.actor.y
    assert rise>5.3
    trip.tick(45,trip.inputs['jump'])
    assert trip.actor.y<=vine.y
    return {'field':STATION,'risePerTick':round(rise,4),'vineTop':vine.y,'climbMultiplier':1.25}


def marked_moon_support(source,engine):
    trip=prepare(source,engine,'columbina')
    configure(trip,['SK09'])
    target=enter_field(trip)
    trip.act('swap')
    assert trip.state.active==2
    approach(trip,target)
    press(trip,'skill2')
    press(trip,'skill3')
    wait(trip,lambda: trip.state.swap==0)
    trip.act('swap')
    assert trip.state.active==1 and trip.state.moonDomain>trip.state.t and trip.state.moonMark>trip.state.t
    approach(trip,target)
    activate(trip,1)
    wait(trip,lambda: any(r.owner==1 and r.kind in ('moon-support','moon-electro')
                          for r in trip.state.reactions.values()))
    return {'field':FIELD,'reactions':[r.kind for r in trip.state.reactions.values()
                                      if r.owner==1 and r.kind.startswith('moon-')]}


def autonomous(source,engine,owner):
    trip=prepare(source,engine,owner)
    trip.restore()
    assert trip.state.companion==owner and trip.frame().storyJoined[owner] and trip.state.active==1
    target=enter_field(trip)
    seq=trip.state.seq
    approach(trip,target)
    wait(trip,lambda: any(event.seq>seq and event.actor==2 and event.kind=='hit'
                          for event in trip.state.events.values()),600)
    assert trip.state.active==1 and not trip.state.holdAllyFire
    return {'restoredCompanion':owner,'aiHitObserved':True}


def browser_trial(source,engine,output):
    trip=prepare(source,engine,'mitya',town=SHELTER)
    return browser_dodge(trip, output)


def browser_dodge(trip, output):
    output.mkdir(parents=True, exist_ok=True)
    owner=trip.state.companion
    write(output/f'{owner}-start.json',trip.snapshot())
    with LabServer(('127.0.0.1',0),Handler,daily_path=':memory:',ranking_path=':memory:',
                   draft_balance=True) as server:
        worker=Thread(target=server.serve_forever,daemon=True)
        worker.start()
        try:
            subprocess.run(['node',str(ROOT/'test_earned_companion_skill_audit.mjs'),str(output),owner],
                           env={**os.environ,'LAB_URL':f'http://127.0.0.1:{server.server_port}/'},
                           cwd=ROOT,check=True,timeout=90)
        finally:
            server.shutdown()
            worker.join()
    return json.loads((output/'browser.json').read_text(encoding='utf-8'))


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--from-save',type=Path,default=SOURCE)
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--browser',action='store_true')
    args=parser.parse_args()
    output=args.output_dir.resolve()
    output.mkdir(parents=True,exist_ok=True)
    engine=runtime(draft_balance=True)
    proof={'sourceSha256':sha256(args.from_save.read_bytes()).hexdigest(),
           'balance':'Existing provisional balance, including durable enemies for repeated hits.'}
    unguarded=guard_baseline(args.from_save,engine,None)
    guard=guard_baseline(args.from_save,engine,'skill3')
    shield=guard_baseline(args.from_save,engine,'skill4')
    assert unguarded['landedDamage']>0 and guard['landedDamage']==unguarded['landedDamage']//2
    assert shield['landedDamage']==0 and shield['shieldAbsorbed']==unguarded['landedDamage']
    defenses={'beidou_1':hare_defense(args.from_save,engine,'beidou','skill1'),
              'beidou_3':guard,'ayaka_3':hare_defense(args.from_save,engine,'ayaka','skill3')}
    proof['sameAttackUnguarded']=unguarded
    cases={}
    for row in CATALOG:
        id=row['id']
        cases[id]=defenses[id] if id in defenses else play_field_skill(args.from_save,engine,row)
        print(id,cases[id].get('hits',cases[id].get('landedDamage')),flush=True)
    proof['manual']=cases
    proof['damagingSkills']=sum(bool(case.get('hits') or case.get('retaliationHit')) for case in cases.values())
    proof['autonomous']={owner:autonomous(args.from_save,engine,owner) for owner in STARTERS}
    proof['mityaTelegraph']=hare_defense(args.from_save,engine,'mitya')
    proof['support']={'shield':shield,'waterHealing':heal_companion(args.from_save,engine),
                      'vineClimb':climb_on_vine(args.from_save,engine),
                      'moonMark':marked_moon_support(args.from_save,engine)}
    assert len(cases)==40 and proof['damagingSkills']==34 and len(proof['autonomous'])==8
    if args.browser:
        proof['chrome']=browser_trial(args.from_save,engine,output)
    write(output/'verification.json',proof)


if __name__=='__main__':
    main()
