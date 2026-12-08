"""Verify condition-gated companion AI and support effects on the earned Lv200 route."""
from argparse import ArgumentParser
from hashlib import sha256
from math import floor
from pathlib import Path

from runtime import runtime
from test_earned_companion_skill_audit import (
    CATALOG, FIELD, HARE, RIDGE, SHELTER, SOURCE, STATION, activate, approach,
    browser_dodge, configure, enter_field, enter_hare, heal_companion, prepare, write,
)
from test_earned_companion_defense import wait


def first_ally_hit(trip, sequence):
    return next((event for event in trip.state.events.values()
                 if event.seq > sequence and event.actor == 2 and event.kind == 'hit'
                 and not event.reaction), None)


def ordinary_fight(source, engine, owner):
    trip = prepare(source, engine, owner)
    target = enter_field(trip)
    approach(trip, target)
    assert trip.core.nextFieldImpact(trip.state, trip.state.actors[2]) is None
    assert not any((enemy.warning or 0) > 0 for enemy in trip.state.enemies.values())
    sequence = trip.state.seq
    trip.act('hold_ally_fire')
    wait(trip, lambda: first_ally_hit(trip, sequence), 220)
    return trip


def no_telegraph(source, engine, owner, excluded):
    trip = ordinary_fight(source, engine, owner)
    actor = trip.state.actors[2]
    assert all(not (actor.cd[key] or 0) for key in excluded), (owner, excluded)
    assert trip.state.active == 1
    return {'field': FIELD, 'ordinaryAttackHit': True, 'skillsNotUsed': excluded}


def prepare_dodge(source, engine, owner):
    trip = prepare(source, engine, owner, town=SHELTER)
    if owner == 'amber':
        # The earned save's attack artifact can kill the Hare during its windup.
        for item in trip.state.inventory['items'].values():
            if item.owner == 2 and item.slot == 2:
                trip.act(f'artifact_remove:{item.id}')
                assert item.owner == 0
    return trip


def dodge(source, engine, owner, key):
    trip = prepare_dodge(source, engine, owner)
    first, actor, eta = enter_hare(trip, shared_ai=True)
    leader = trip.state.actors[1]
    hp, leader_hp = actor.hp, leader.hp
    assert actor.lock == 0 and not (actor.cd[key] or 0)
    trip.act('hold_ally_fire')
    trip.tick(1)
    chosen = (actor.cd[key] or 0) > 0
    if chosen:
        assert actor.inv > 0
    wait(trip, lambda: first.tick > first.move.windup, 100)
    return {'field': RIDGE, 'boss': HARE, 'attack': first.move.id, 'key': key,
            'secondsToImpact': round(eta, 4), 'choseDefense': chosen,
            'companionDamage': hp - actor.hp, 'travelerDamage': leader_hp - leader.hp}


def continuous_hare(source, engine, owner):
    trip = prepare_dodge(source, engine, owner)
    trip.act('hold_ally_fire')
    trip.travel(RIDGE)
    actor = trip.state.actors[2]
    hp = actor.hp
    trip.approach(728, 480, '岩兎の予兆')
    slot = trip.state.fieldSlots[HARE]
    wait(trip, lambda: slot.cast and slot.cast.move.id == 'RH01'
         and slot.cast.tick > slot.cast.move.windup, 240)
    assert not trip.state.holdAllyFire and actor.hp == hp
    if owner == 'amber':
        assert slot.cast.seen[2] and actor.cd.skill4 > 0
    else:
        assert not slot.cast.seen[2] and actor.floatUntil > trip.state.t
    return {'field': RIDGE, 'attack': slot.cast.move.id, 'hpLost': hp - actor.hp,
            'defense': 'jump' if owner == 'amber' else 'float'}


def beidou(source, engine, counter_on_cooldown):
    trip = prepare(source, engine, 'beidou', town=SHELTER)
    trip.travel(RIDGE)
    if counter_on_cooldown:
        trip.act('swap')
        assert trip.state.active == 2
        trip.act('skill1')
        assert trip.actor.cd.skill1 > 0
        wait(trip, lambda: trip.state.swap == 0)
        trip.act('swap')
    # Move within retaliation range for the counter case, using normal movement.
    trip.approach(728 if counter_on_cooldown else 845, 480, '岩兎の予兆')
    actor = trip.state.actors[2]

    def imminent():
        impact = trip.core.nextFieldImpact(trip.state, actor)
        return impact is not None and impact <= .4

    wait(trip, imminent, 900)
    first = trip.state.fieldSlots[HARE].cast

    assert first.move.id == 'RH01' and trip.state.active == 1
    assert bool(actor.cd.skill1) == counter_on_cooldown
    hp = actor.hp
    trip.act('hold_ally_fire')
    trip.tick(1)
    counter = actor.counterCast
    if counter_on_cooldown:
        assert actor.guardUntil > trip.state.t and not counter
    else:
        assert counter and not actor.cd.skill3
    wait(trip, lambda: first.tick > first.move.windup, 100)
    # The guard can finish its action lock early enough for AI to add the shield.
    shield = actor.thunderShield
    shield_absorbed = floor(actor.maxhp * .18) - (shield.hp if shield else 0) if actor.cd.skill4 else 0
    mitigated = hp - actor.hp + shield_absorbed
    assert first.seen[2] and mitigated == (8 if counter_on_cooldown else 0)
    counter_hits = 0
    if counter:
        boss = trip.state.fieldSlots[HARE].enemy
        wait(trip, lambda: counter.remaining == 0, 100)
        counter_hits = counter.contactHits[boss.id]
        assert counter_hits == 5
    return {'field': RIDGE, 'attack': first.move.id, 'counterOnCooldown': counter_on_cooldown,
            'afterGuard': mitigated, 'shieldAbsorbed': shield_absorbed,
            'hpLost': hp - actor.hp, 'counterHitsOnBoss': counter_hits}


def air_barrage(source, engine):
    trip = prepare(source, engine, 'wanderer')
    target = enter_field(trip)
    approach(trip, target)
    actor = trip.state.actors[2]
    assert actor.ground and not actor.floatUntil and not actor.cd.skill2
    trip.act('hold_ally_fire')
    wait(trip, lambda: (actor.floatUntil or 0) > trip.state.t, 180)
    assert not actor.cd.skill2
    wait(trip, lambda: (actor.cd.skill2 or 0) > 0, 400)
    assert not actor.ground and actor.floatUntil > trip.state.t
    barrage = next(cast for cast in trip.state.pending.values() if cast.key == 'wanderer:skill2')
    altitude = actor.y
    wait(trip, lambda: barrage.remaining == 0, 80)
    assert barrage.contactHits[target.id] == 6
    return {'field': FIELD, 'castOnlyInFlight': True, 'castAltitude': altitude,
            'hitsOnTarget': barrage.contactHits[target.id]}


def burning(source, engine):
    trip = prepare(source, engine, 'emilie')
    trip.act('weapon_equip:traveler:SW07')
    assert trip.core.equippedWeapon(trip.state, 'traveler') == 'SW07'
    for item in trip.state.inventory['items'].values():
        if item.owner == 1 and item.slot in (2, 3):
            trip.act(f'artifact_remove:{item.id}')
            assert item.owner == 0
    configure(trip, ['SK13', 'SK21'])
    target = enter_field(trip)
    approach(trip, target)
    ally = trip.state.actors[2]
    rows = []
    watch = engine[0].eval("""function(C, state, record)
      local hit=C.enemyHitDamage
      C.enemyHitDamage=function(s,cast,e,mult,element,resist)
        local damage,critical=hit(s,cast,e,mult,element,resist)
        if s==state and cast.id==2 and cast.key and cast.key:match('^emilie:') then
          record(cast.key,e.id,damage,C.damageBonus(s,cast,element,e),
                 e.burning~=nil and e.burning.remaining>0)
        end
        return damage,critical
      end
      return function() C.enemyHitDamage=hit end
    end""")
    reset = watch(trip.core, trip.state, lambda key, enemy, damage, bonus, burning:
                  rows.append({'cast': key, 'target': enemy, 'damage': damage,
                               'bonus': round(bonus, 4), 'burning': burning}))
    try:
        trip.act('hold_ally_fire')
        wait(trip, lambda: bool(rows), 160)
        assert not ally.cd.skill3 and all(not row['burning'] for row in rows)
        activate(trip, 1)
        wait(trip, lambda: bool(target.burning), 220)
        wait(trip, lambda: (ally.burnBoostUntil or 0) > trip.state.t, 180)
        wait(trip, lambda: any(row['target'] == target.id and row['burning'] and row['bonus'] >= .3
                              for row in rows), 220)
        wait(trip, lambda: not target.burning, 400)
        assert ally.burnBoostUntil > trip.state.t
        index = len(rows)
        wait(trip, lambda: any(row['target'] == target.id and not row['burning'] and row['bonus'] < .3
                              for row in rows[index:]), 220)
    finally:
        reset()
    return {'field': FIELD, 'target': target.spawnId, 'hits': [row for row in rows if row['target'] == target.id],
            'didNotUseWithoutBurning': True, 'usedWithBurning': True}


def vine_climb(source, engine):
    trip = prepare(source, engine, 'kachina')
    configure(trip, ['SK16'])
    trip.act('hold_ally_fire')
    trip.approach(330, 480, '駅の登攀路')
    ally = trip.state.actors[2]
    assert not ally.cd.skill3 and not ally.climbIntent
    activate(trip, 1)
    vine = next(p for p in trip.state.platforms.values() if p.structure == 'vine')
    trip.approach(vine.x + vine.w / 2, 480, '蔦の根元')
    assert not ally.cd.skill3 and not ally.climbIntent
    for _ in range(40):
        if trip.actor.y <= vine.y:
            break
        trip.tick(1, trip.inputs['jump'])
    assert trip.actor.y <= vine.y
    wait(trip, lambda: bool(ally.climbIntent and ally.cd.skill3), 220)
    assert trip.core.traversalRate(trip.state, ally) == 1.25
    y = ally.y
    trip.tick(1)
    rise = y - ally.y
    assert rise > 5.3
    wait(trip, lambda: ally.y <= vine.y + 1, 180)
    trip.travel('white-pass-woods')
    assert not ally.climbIntent and trip.core.traversalRate(trip.state, ally) == 1
    return {'field': STATION, 'groundOnlyDoesNotTrigger': True,
            'climbMultiplier': 1.25, 'pixelsPerTick': round(rise, 4), 'reachedVineTop': True}


def lunar_support(source, engine):
    trip = prepare(source, engine, 'columbina')
    configure(trip, ['SK13'])
    target = enter_field(trip)
    approach(trip, target)
    trip.act('hold_ally_fire')
    trip.tick(1)
    assert trip.state.moonDomain > trip.state.t and not trip.state.moonMark
    wait(trip, lambda: trip.state.moonMark > trip.state.t, 150)
    assert trip.state.moonDomain > trip.state.t
    activate(trip, 1)
    wait(trip, lambda: any(reaction.kind in ('moon-support', 'moon-dendro')
                          and reaction.owner == 1 and reaction.target == target.id
                          for reaction in trip.state.reactions.values()), 130)
    reactions = [reaction.kind for reaction in trip.state.reactions.values()
                 if reaction.owner == 1 and reaction.target == target.id]
    return {'field': FIELD, 'domainBeforeMark': True, 'travelerReactions': reactions}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save', type=Path, default=SOURCE)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--browser', action='store_true')
    args = parser.parse_args()
    source = args.from_save
    engine = runtime(draft_balance=True)
    defenses = {}
    normal = {}
    for owner, skill, key in (('amber', 'amber_3', 'skill4'), ('wanderer', 'wanderer_3', 'skill3'),
                              ('ayaka', 'ayaka_3', 'skill3'), ('mitya', 'mitya_3', 'skill3')):
        normal[owner] = no_telegraph(source, engine, owner, [key])
        defenses[skill] = dodge(source, engine, owner, key)
        print(skill, defenses[skill], flush=True)

    assert all(case['choseDefense'] and case['companionDamage'] == 0
               and case['travelerDamage'] == 17 for case in defenses.values()), defenses
    normal['beidou'] = no_telegraph(source, engine, 'beidou', ['skill1', 'skill3'])
    cases = {**defenses, 'beidou_1': beidou(source, engine, False),
             'beidou_3': beidou(source, engine, True), 'wanderer_2': air_barrage(source, engine),
             'emilie_3': burning(source, engine), 'kachina_3': vine_climb(source, engine)}
    expected = {row['id'] for row in CATALOG
                if row['condition'] in {'danger', 'telegraph', 'floating', 'burning', 'traversal'}}
    assert set(cases) == expected
    proof = {'sourceSha256': sha256(source.read_bytes()).hexdigest(), 'draftBalance': True,
             'conditions': cases, 'noTelegraph': normal, 'lunarSupport': lunar_support(source, engine),
             'continuousAi': {owner: continuous_hare(source, engine, owner)
                              for owner in ('amber', 'wanderer')},
             'healingAfterDamage': heal_companion(source, engine)}
    assert proof['healingAfterDamage']['hpRecovered'] == 3.75
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.browser:
        proof['chrome'] = {owner: browser_dodge(prepare_dodge(source, engine, owner),
                                               args.output.parent / owner)
                           for owner in ('amber', 'wanderer')}
    write(args.output, proof)
    print(f'{len(cases)} catalog conditions verified on the earned route.', flush=True)


if __name__ == '__main__':
    main()
