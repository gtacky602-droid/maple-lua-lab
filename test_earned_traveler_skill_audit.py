"""Audit Traveler unlocks on earned campaign checkpoints and casts on authored fields."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess
from threading import Thread

from runtime import ROOT, runtime
from savegame import validate_save
from server import Handler, LabServer
from test_earned_survey_itineraries import SurveyJourney, nodes


SOURCE = ROOT/'work/natlan-browser-journey/staged/cap-lua/lv200-save.json'
REGIONAL = ROOT/'work/campaign-all-regional-sides/work'
CATALOG = [
    row for row in json.loads((ROOT/'content/skill-catalog.json').read_text(encoding='utf-8'))['skills']
    if row['owner'] == 'traveler'
]
MILESTONES = [
    'mondstadt-fresh-route/lv9-save.json', 'mondstadt-fresh-route/lv16-save.json',
    'mondstadt-fresh-route/liyue-save.json', 'liyue-fresh-route/ferry-ready-save.json',
    'liyue-fresh-route/inazuma-save.json', 'inazuma-fresh-route/boat-ready-save.json',
    'inazuma-fresh-route/sumeru-save.json', 'sumeru-fresh-route/fontaine-ready-save.json',
    'sumeru-fresh-route/fontaine-save.json', 'fontaine-fresh-route/natlan-ready-save.json',
    'fontaine-fresh-route/natlan-save.json', 'natlan-fresh-route/nod-ready-save.json',
    'natlan-fresh-route/nod-save.json', 'nod-fresh-route/snow-ready-save.json',
    'nod-fresh-route/snezhnaya-save.json', 'snez-fresh-route/train-save.json',
    'snez-fresh-route/white-pass-save.json', 'cap-fresh-route/lv165-save.json',
    'cap-fresh-route/lv180-save.json', 'cap-fresh-route/lv200-save.json',
]
ELEMENT_REGIONS = dict(風='モンド', 岩='璃月', 雷='稲妻', 草='スメール',
                       水='フォンテーヌ', 炎='ナタ', 氷='スネージナヤ')
PARTNER = {'SK54':'columbina', 'SK55':'columbina', 'SK56':'wanderer', 'SK57':'beidou'}
ALIASES = {'SK01':'skill1', 'SK02':'skill2'}
STATION, FIELD = 'white-pass-station', 'dawn-crystal-field'


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def unlock_matrix(root, engine):
    lua, core = engine
    cases = []
    earliest = {}
    for name in MILESTONES:
        raw = (root/name).read_bytes()
        save = validate_save(json.loads(raw))
        story, level = save['story'], save['progression']['level']
        assert story['active'] and story['quests']
        regions = {nodes[id]['region'] for id in story['visited'] if id in nodes and
                   not nodes[id].get('branch') and not nodes[id].get('hiddenGroup')}
        state = core.restore(lua.table_from(save, recursive=True), 12)
        available = []
        for row in CATALOG:
            id, number = row['id'], int(row['id'][2:])
            required = {ELEMENT_REGIONS[element] for element in row['elements'] if element != '光界'}
            if number in (54, 55):
                required = {'ナド・クライ'}
            if number in (56, 57):
                required = {'スネージナヤ'}
            if number >= 58:
                required = set(ELEMENT_REGIONS.values())
            expected = level >= row['unlock_level'] and required <= regions
            unlocked = core.growthSkillCondition(state, id) is True
            assert unlocked == expected, (name, id, level, sorted(required-regions))
            if unlocked:
                available.append(id)
                earliest.setdefault(id, {'level':level, 'checkpoint':name})
        cases.append({'checkpoint':name, 'sha256':sha256(raw).hexdigest(), 'level':level,
                      'node':story['node'], 'unlocked':available})
    assert len(earliest) == 60
    return {'cases':cases, 'firstAvailableCheckpoint':earliest,
            'includes': 'Regional and level requirements. Conditional partners, gauge and terrain are checked in combat.'}


def configure(trip, *slots):
    columns = [list(sequence) for sequence in slots]
    columns.extend([] for _ in range(8-len(columns)))
    accepted, explanation = trip.core.configure(trip.state, trip.lua.table_from(columns, recursive=True))
    assert accepted, explanation


def ready(source, engine, id):
    trip = SurveyJourney(source.resolve(), engine, select_traveler=True)
    trip.warp(STATION)
    if id in PARTNER:
        trip.act('companion:'+PARTNER[id])
        assert trip.state.companion == PARTNER[id]
    trip.act('hold_ally_fire')
    trip.act('weapon_equip:traveler:SW07')
    assert trip.core.equippedWeapon(trip.state, 'traveler') == 'SW07'
    for item in list(trip.state.inventory['items'].values()):
        if item.owner == 1 and item.slot in (2, 3):
            trip.act('artifact_remove:'+str(item.id))
    return trip


def enter(trip, id):
    field = 'white-pass-woods' if id == 'SK46' else FIELD
    if trip.state.story.visited[field]:
        trip.warp(field)
    else:
        trip.travel(field)
    if id == 'SK46':
        return
    target = min((e for e in trip.state.enemies.values() if e.y==480 and e.hp>0), key=lambda e:e.x)
    trip.approach(max(24, target.x-(26 if id in ('SK18','SK34','SK45') else 55)), 480, id)
    trip.tick(1, trip.inputs['right'])


def activate(trip, slot):
    trip.act('slot'+str(slot))
    trip.tick(1)


def recharge(trip, required):
    attack = trip.lua.table(attack=True)
    for _ in range(24):
        if trip.state.gauge >= required:
            return
        enemy = min((e for e in trip.state.enemies.values() if e.y==480 and e.hp>0),
                    key=lambda e:abs(e.x-trip.actor.x))
        trip.approach(max(24,enemy.x-55),480,'共通ゲージの再充填')
        trip.tick(1,trip.inputs['right'])
        trip.tick(300,attack)
    assert trip.state.gauge >= required


def observed_utility(trip, id):
    state, actor = trip.state, trip.actor
    if id == 'SK03':
        return actor.haste > 0
    if id == 'SK04':
        return state.updraft is not None and actor.vy < 0
    if id == 'SK06':
        return state.rockWall is not None and state.rockWall.hp > 0
    if id in ('SK08','SK16'):
        return any(p.structure==('stone' if id=='SK08' else 'vine') for p in state.platforms.values())
    if id == 'SK18':
        return state.healingField is not None
    if id == 'SK37':
        return state.coralWall is not None
    if id == 'SK46':
        return actor.grapple is not None
    if id == 'SK58':
        return actor.light > 0 and state.gauge <= 40
    return False


def combat(source, engine, row, *, draft_balance=False):
    id = row['id']
    key = ALIASES.get(id,id)
    trip = ready(source, engine, id)
    configure(trip, [id], ['SK58'], ['SK10'], ['SK13','SK21'])
    enter(trip, id)
    trip.tick(math.ceil(max(trip.actor.cd[key] or 0,trip.actor.lock)*60)+1)
    rejected = None
    if id in ('SK34','SK45'):
        if id=='SK34':
            assert trip.actor.ground
        activate(trip, 1)
        rejected = trip.state.skillNotice
        assert rejected and trip.state.macro is None and not (trip.actor.cd[key] or 0)
    if id == 'SK34':
        trip.act('jump')
        trip.tick(2, trip.inputs['jump'])
        assert not trip.actor.ground
    if id == 'SK45':
        for _ in range(8):
            if trip.actor.hp < trip.actor.maxhp:
                break
            trip.tick(30)
        assert trip.actor.hp < trip.actor.maxhp
        activate(trip, 4)
        trip.tick(55)
        assert any(e.burning for e in trip.state.enemies.values())
    if id == 'SK59':
        activate(trip, 2)
        trip.tick(26)
        activate(trip, 3)
        trip.tick(53)
        assert trip.state.echoSource and trip.state.echoSource.cast.key == 'SK10'
    trip.tick(math.ceil(trip.actor.lock*60))

    before_damage, before_hp = trip.state.damage, trip.actor.hp
    burning = [e for e in trip.state.enemies.values() if e.burning]
    before_returns = trip.state.returns
    activate(trip, 1)
    assert trip.state.macro is None and not trip.state.skillNotice, (id, trip.state.skillNotice)
    cooldown = trip.actor.cd[key]
    assert cooldown and abs(cooldown+1/60-row['cooldown_seconds'])<0.025, (id,cooldown)
    utility = observed_utility(trip,id)
    if id == 'SK45':
        utility = any(e.burning is None for e in burning)
        healed = trip.actor.hp-before_hp
        assert healed>0
    if id == 'SK46':
        target = trip.state.grappleNodes[trip.state.selectedGrapple]
        trip.tick(35)
        assert (trip.actor.x,trip.actor.y)==(target.x,target.y)
    trip.tick(30)
    remaining = trip.actor.cd[key]
    if remaining and remaining > 0.1 and id not in ('SK34','SK46','SK58','SK59','SK60'):
        activate(trip, 1)
        assert trip.actor.cd[key] < remaining
        trip.act('cancel_macro')
    trip.tick(735)
    damage = trip.state.damage-before_damage
    assert trip.state.returns==before_returns and trip.actor.hp>0 and trip.state.active==1
    if row['damage_segments'] or id=='SK59':
        assert damage>0, (id, damage)
    else:
        assert utility, id

    result = {'catalogLevel':row['unlock_level'],'skill':row['name'],'field':trip.state.story.node,
              'draftBalance':draft_balance,
              'cooldownAtActivationSeconds':round(cooldown+1/60,3),
              'fieldDamageDelta':damage,'nonDamageEffectObserved':utility,'missingContextFeedback':rejected}
    if id == 'SK45':
        result['burningConsumed'] = utility
        result['hpRecovered'] = healed
    remaining = trip.actor.cd[key] or 0
    if id == 'SK59':
        remaining=max(remaining,trip.actor.cd.SK58 or 0)
    trip.tick(math.ceil(remaining*60)+2)
    assert trip.actor.cd[key] == 0 and trip.state.returns == before_returns
    if id == 'SK34':
        trip.act('jump')
        trip.tick(2, trip.inputs['jump'])
    if id == 'SK45':
        activate(trip, 4)
        trip.tick(67)
        assert any(e.burning for e in trip.state.enemies.values())
    if id == 'SK46':
        trip.act('grapple_next')
        next_node = trip.state.grappleNodes[trip.state.selectedGrapple]
        trip.approach(next_node.x-240,480,id)
    if id in ('SK58','SK59','SK60'):
        recharge(trip,100 if id=='SK60' else 60)
        trip.tick(math.ceil(trip.actor.lock*60)+1)
        result['gaugeRecoveredForRecast'] = trip.state.gauge
    if id == 'SK59':
        activate(trip,2)
        trip.tick(26)
        activate(trip,3)
        trip.tick(53)
        assert trip.state.echoSource.cast.key=='SK10' and trip.actor.light>0
    activate(trip, 1)
    assert trip.state.macro is None and trip.actor.cd[key]>0, (id,trip.state.skillNotice)
    assert trip.state.returns==before_returns and trip.actor.hp>0 and trip.state.active==1
    result['recastAfterCooldown'] = True
    return result


def browser_trial(source, engine, output):
    trip = ready(source, engine, 'SK34')
    configure(trip, ['SK34'], ['SK45'], ['SK13','SK21','SK45'], ['SK10'])
    write(output/'browser-start.json', trip.snapshot())
    with LabServer(('127.0.0.1',0), Handler, daily_path=':memory:', ranking_path=':memory:',
                   draft_balance=True) as server:
        worker=Thread(target=server.serve_forever,daemon=True)
        worker.start()
        try:
            subprocess.run(['node',str(ROOT/'test_earned_traveler_skill_audit.mjs'),str(output)],
                           env={**os.environ,'LAB_URL':f'http://127.0.0.1:{server.server_port}/'},
                           cwd=ROOT,check=True,timeout=90)
        finally:
            server.shutdown()
            worker.join()
    return json.loads((output/'browser.json').read_text(encoding='utf-8'))


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--progression-root',type=Path,default=REGIONAL)
    parser.add_argument('--from-save',type=Path,default=SOURCE)
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--browser',action='store_true')
    args=parser.parse_args()
    args.output_dir.mkdir(parents=True,exist_ok=True)
    engine=runtime()
    draft=runtime(draft_balance=True)
    matrix=unlock_matrix(args.progression_root,engine)
    write(args.output_dir/'unlock-matrix.json',matrix)
    cases={}
    for row in CATALOG:
        id=row['id']
        # Keep enemies alive for the preparation hit, follow-up, and sustained gauge recovery.
        use_draft=id in ('SK45','SK58','SK59','SK60')
        cases[id]=combat(args.from_save,draft if use_draft else engine,row,draft_balance=use_draft)
        print(id,cases[id]['fieldDamageDelta'],flush=True)
    proof={'sourceSha256':sha256(args.from_save.read_bytes()).hexdigest(),
           'unlock':matrix,'combat':cases}
    if args.browser:
        proof['chrome']=browser_trial(args.from_save,draft,args.output_dir.resolve())
    write(args.output_dir/'verification.json',proof)
    print('All 60 Traveler skills activated on authored fields; all 60 milestone requirements agreed.')


if __name__=='__main__':
    main()
