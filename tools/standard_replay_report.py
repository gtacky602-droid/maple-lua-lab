"""Verify the standard campaign save chain and measure its simulated route time."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

CHECKPOINTS = [
    ('mondstadt', 'liyue-save', 20, 'liyue-harbor'),
    ('liyue', 'inazuma-save', 40, 'inazuma-port'),
    ('inazuma', 'sumeru-save', 60, 'sumeru-hub'),
    ('sumeru', 'fontaine-save', 80, 'fontaine-hub'),
    ('fontaine', 'natlan-save', 100, 'natlan-hub'),
    ('natlan', 'nod-save', 120, 'nod-town'),
    ('nod', 'snezhnaya-save', 140, 'snezhnaya-hub'),
    ('snez', 'white-pass-save', 160, 'white-pass-station'),
    ('cap', 'lv200-save', 200, 'white-pass-station'),
]


def _sum_hunts(hunts, time_key, kill_key='kills'):
    seconds = kills = 0
    for row in hunts:
        seconds += row[time_key]
        kills += row[kill_key]
    return seconds, kills


def _route_segments(region, log, level):
    if region == 'cap':
        milestones = {row['id']: row for row in log['milestones']}
        split = milestones['lv180']['seconds']
        finish = milestones['lv200']['seconds']
        hunts = log['hunts']
        first = (row for row in hunts if row['toLevel'] <= 180)
        later = (row for row in hunts if row['toLevel'] > 180)
        return [(180, split, *_sum_hunts(first, 'autoSeconds', 'autoKills')),
                (200, finish-split, *_sum_hunts(later, 'autoSeconds', 'autoKills'))]

    elapsed = log['route'][-1]['seconds']
    if region == 'mondstadt':
        hunt = log['hunt']
        seconds, kills = hunt['seconds'], hunt['kills']
    elif region in ('liyue', 'inazuma'):
        seconds, kills = _sum_hunts(log['hunting'], 'seconds')
    elif region == 'snez':
        seconds, kills = _sum_hunts(log['hunts'], 'huntSeconds')
    else:
        seconds, kills = _sum_hunts(log['hunts'], 'seconds')
    return [(level, elapsed, seconds, kills)]


def _measure_pace(root, segments):
    design_path = 'docs/balance/EXPERIENCE_50H_V01.json'
    design = json.loads((root / design_path).read_bytes())
    targets = {(row['from_level'], row['to_level']): row for row in design['bands']}
    rows = []
    previous = 1
    for end, elapsed, hunting, kills in segments:
        assert 0 <= hunting <= elapsed and kills >= 0, (previous, end, elapsed, hunting, kills)
        target = targets[previous, end]
        goal = target['active_hours_goal'] * 3600
        rate = target['modeled_kills_per_hunting_minute']
        design_hunt = round(goal * target['hunt_time_fraction_draft'], 2)
        route_time = elapsed - hunting
        replay_rate = round(kills * 60 / hunting, 2) if hunting > 0 else None
        rows.append(dict(fromLevel=previous, toLevel=end, replaySeconds=round(elapsed, 2),
                         huntSeconds=round(hunting, 2), otherRouteSeconds=round(route_time, 2),
                         huntKills=kills, replayKillsPerHuntMinute=replay_rate,
                         designSeconds=goal, designHuntSeconds=design_hunt,
                         designOtherRouteSeconds=round(goal-design_hunt, 2), designKillsPerHuntMinute=rate,
                         atDesignHuntRateSeconds=round(route_time + kills * 60 / rate, 2)))
        previous = end

    totals = {field: round(sum(row[field] for row in rows), 2) for field in (
        'replaySeconds', 'huntSeconds', 'otherRouteSeconds', 'huntKills',
        'designSeconds', 'designHuntSeconds', 'designOtherRouteSeconds', 'atDesignHuntRateSeconds',
    )}
    return dict(designSource=design_path, clock='Lua simulation time during the scripted campaign',
                otherRouteScope='Travel, quests, boss fights, recovery, inventory and miscellaneous replay time.',
                rateScenario='Replay hunt kill count at the draft rate for each band, plus measured other route time.',
                totals=totals, bands=rows)


def record_standard_replay(root, command='python test_cap_fresh_route.py --replay', through=200, *, artifact_root=None):
    outputs = artifact_root or root
    if through not in {row[2] for row in CHECKPOINTS}:
        raise ValueError(f'No standard campaign checkpoint at Lv{through}')
    rows = []
    elapsed = []
    completed = set()
    for region, filename, level, arrival in CHECKPOINTS:
        if level > through:
            break
        path = outputs / 'work' / (region + '-fresh-route') / (filename + '.json')
        raw = path.read_bytes()
        save = json.loads(raw)
        story, progression = save['story'], save['progression']
        assert (story['node'], progression['level']) == (arrival, level)
        reported = {qid for qid, state in story['quests'].items() if state['status'] == 'complete'}
        assert completed <= reported, (region, completed - reported)
        trace = json.loads((outputs / 'evidence' / (region + '-fresh-route.json')).read_bytes())
        source = trace.get('sourceSha256')
        if rows:
            assert source == rows[-1]['saveSha256'], (region, source, rows[-1]['saveSha256'])
        if region != 'cap':
            assert trace['route'][-1]['id'] == arrival
        elapsed.extend(_route_segments(region, trace, level))
        rows.append(dict(segment=region, arrival=arrival, level=level,
                         totalExp=progression['total'], completedQuests=len(reported),
                         kills=save['kills'], saveFile=path.relative_to(root).as_posix(),
                         saveSha256=sha256(raw).hexdigest(),
                         **({'sourceSha256':source} if source else {})))
        completed = reported
    graph = (root / 'content/story-graph.json').read_bytes()
    report = dict(command=command, profile='standard',
                  startLevel=1, verifiedThroughLevel=through, worldGraphSha256=sha256(graph).hexdigest(),
                  checkpoints=rows, pace=_measure_pace(root, elapsed))
    name = 'standard-campaign-checkpoints.json' if through == 200 else f'standard-campaign-through-lv{through}.json'
    output = outputs / 'evidence' / name
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    return output


def compare_stopover_replays(root):
    """Join the two measured Lv160–200 runs to their shared Lv1–160 campaign."""
    standard = json.loads((root/'evidence/standard-campaign-checkpoints.json').read_bytes())
    source = (root/'work/snez-fresh-route/white-pass-save.json').read_bytes()
    source_digest = sha256(source).hexdigest()
    original_quests = json.loads(source)['story']['quests']
    graph_digest = sha256((root/'content/story-graph.json').read_bytes()).hexdigest()
    assert standard['worldGraphSha256'] == graph_digest
    early_saves = [row for row in standard['checkpoints'] if row['level'] <= 160]
    assert early_saves[-1]['saveSha256'] == source_digest
    opening_reports = early_saves[-1]['completedQuests']
    early_bands = [row for row in standard['pace']['bands'] if row['toLevel'] <= 160]
    standard_end = (root/'work/cap-fresh-route/lv200-save.json').read_bytes()
    assert sha256(standard_end).hexdigest() == standard['checkpoints'][-1]['saveSha256']
    early_seconds = sum(row['replaySeconds'] for row in early_bands)
    early_hunting = sum(row['huntSeconds'] for row in early_bands)
    early_kills = sum(row['huntKills'] for row in early_bands)
    routes, through_185 = {}, None
    for name in ('direct', 'stopover'):
        directory = root/'work/campaign-pace-cadence'/name
        run = json.loads((directory/'pace.json').read_bytes())
        assert run['sourceSha256'] == source_digest and run['startingLevel'] == 160 and run['endLevel'] == 200
        assert run['partyWipes'] == 0
        raw_save = (directory/'lv200-save.json').read_bytes()
        end = json.loads(raw_save)
        if name == 'direct':
            assert end == json.loads(standard_end)
        reported = {id for id, row in end['story']['quests'].items() if row['status'] == 'complete'}
        assert all(end['story']['quests'][id] == row for id, row in original_quests.items() if row['status'] == 'complete')
        milestones = {row['id']: row for row in run['milestones']}
        shared_route = run['milestones'][:list(milestones).index('lv185')+1]
        if through_185 is None:
            through_185 = shared_route
        else:
            assert through_185 == shared_route
        before_cap = milestones['lv200']
        assert abs(sum(before_cap['activitySeconds'].values())+before_cap['otherSeconds']-before_cap['seconds']) <= .04
        assert abs(sum(hunt['autoSeconds'] for hunt in run['hunts'])-before_cap['activitySeconds']['hunt']) <= .04
        quests = run.get('stopover', {}).get('reports', [])
        assert len(quests) == (3 if name == 'stopover' else 0)
        assert all(row['quest'] in reported and end['story']['quests'][row['quest']]['cycles'] == 1 for row in quests)
        assert len(reported)-opening_reports == len(run['growthQuests']) + len(quests)
        total = round(early_seconds + before_cap['seconds'], 2)
        hunting = round(early_hunting + before_cap['activitySeconds']['hunt'], 2)
        hunt_kills = early_kills + sum(hunt['autoKills'] for hunt in run['hunts'])
        routes[name] = dict(
            fullCampaign=dict(seconds=total,huntSeconds=hunting,otherSeconds=round(total-hunting,2),
                              huntKills=hunt_kills,completedQuests=len(reported)),
            lateGame=before_cap, inventoryStops=run['inventoryStops'], equipmentChanges=len(run['equipment']),
            partyWipes=run['partyWipes'], endSaveSha256=sha256(raw_save).hexdigest(),
            stopoverReports=quests, milestones=list(milestones.values()),
        )
        if name == 'stopover':
            routes[name]['stopover'] = {key: run['stopover'][key] for key in (
                'seconds', 'resumedFerryArrivedAt', 'remainingVoyageSeconds', 'restoredReports',
            )}
    design = standard['pace']['totals']
    assert abs(routes['direct']['fullCampaign']['seconds'] - design['replaySeconds']) <= .02
    report = dict(
        level160SaveSha256=source_digest, worldGraphSha256=graph_digest, startingReports=opening_reports,
        standardEndSaveSha256=sha256(standard_end).hexdigest(), directSaveStateMatchesStandard=True,
        openingCampaign=dict(seconds=round(early_seconds,2),huntSeconds=round(early_hunting,2),
                             huntKills=early_kills,checkpoints=early_saves),
        fork=through_185[-1], routes=routes,
        target={key:design[key] for key in ('designSeconds','designHuntSeconds','designOtherRouteSeconds')},
        clock='Lua time before first reaching Lv200. Built-in auto battle for hunts, normal inputs for the detour. '
              'Movement during other activities is attributed to travel, except the entire stopover is measured together. '
              'Menu decisions, reading and player input latency are outside this clock.',
    )
    output = root/'evidence/campaign-pace-stopover-lua.json'
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    return output


def compare_hunt_trial_replays(root):
    """Check the save chain and join the two Lv100–200 replays to their shared prefix."""
    def read(path):
        return json.loads((root/path).read_bytes())

    standard = read('evidence/standard-campaign-checkpoints.json')
    trial = read('evidence/hunt-pace-trial-campaign-lua.json')
    prefix = round(sum(b['replaySeconds'] for b in standard['pace']['bands'] if b['toLevel'] <= 100), 2)
    graph_digest = sha256((root/'content/story-graph.json').read_bytes()).hexdigest()
    assert graph_digest == standard['worldGraphSha256']
    checks = {row['level']:row for row in standard['checkpoints']}
    assert checks[100]['saveSha256'] == trial['regions']['natlan']['sourceSha256']
    work = Path('work/hunt-pace-cap')
    routes = {}
    for profile, seed, early_seconds, seed_digest in (
        ('standard', Path('work/nod-fresh-route/snezhnaya-save.json'),
         trial['totals']['standardSeconds'], checks[140]['saveSha256']),
        ('combined', Path('work/hunt-pace-trial/campaign/nod/snezhnaya-save.json'),
         trial['totals']['trialSeconds'], trial['endSaveSha256']),
    ):
        white_dir, cap_dir = work/profile/'white-pass', work/profile/'cap'
        white = read(white_dir/'snez-fresh-route.json')
        cap = read(cap_dir/'pace.json')
        white_raw = (root/white_dir/'white-pass-save.json').read_bytes()
        cap_raw = (root/cap_dir/'lv200-save.json').read_bytes()
        assert white['profile'] == cap['profile'] == profile
        assert sha256((root/seed).read_bytes()).hexdigest() == seed_digest == white['sourceSha256']
        assert sha256(white_raw).hexdigest() == white['saveSha256'] == cap['sourceSha256']
        assert sha256(cap_raw).hexdigest() == cap['saveSha256']
        if profile == 'standard':
            for level, raw, path in (
                (160, white_raw, 'work/snez-fresh-route/white-pass-save.json'),
                (200, cap_raw, 'work/cap-fresh-route/lv200-save.json'),
            ):
                reference = (root/path).read_bytes()
                assert sha256(reference).hexdigest() == checks[level]['saveSha256']
                # Lua can enumerate save keys in a different order for the same state.
                assert json.loads(raw) == json.loads(reference)
        start, finish = read(seed), json.loads(cap_raw)
        prior = {qid:record for qid,record in start['story']['quests'].items() if record['status']=='complete'}
        reported = {qid:record for qid,record in finish['story']['quests'].items() if record['status']=='complete'}
        assert all(reported[qid] == record for qid,record in prior.items())
        assert finish['progression']['level'] == 200 and finish['progression']['xp'] == 0
        white_seconds = white['route'][-1]['seconds']
        cap_bands = [{'endLevel':level, 'seconds':round(seconds,2),
                      'huntSeconds':round(hunt_seconds,2), 'huntKills':kills}
                     for level, seconds, hunt_seconds, kills in _route_segments('cap', cap, 200)]
        full_seconds = round(prefix + early_seconds + white_seconds + sum(b['seconds'] for b in cap_bands), 2)
        routes[profile] = dict(lv100To140Seconds=early_seconds, lv140To160Seconds=white_seconds,
                               lateBands=cap_bands, lv1To200Seconds=full_seconds, retainedQuests=len(prior),
                               completedQuests=len(reported), partyWipes=white['partyWipes']+cap['partyWipes'],
                               equippedItems=sum(row['owner']>0 for row in finish['inventory']['items']),
                               capHunt=cap['cap'], savedProgression=finish['progression'],
                               saveSha256={140:seed_digest, 160:white['saveSha256'], 200:cap['saveSha256']})
    assert routes['standard']['lv1To200Seconds'] == standard['pace']['totals']['replaySeconds']
    playable = root/'evidence/hunt-pace-cap-save.json'
    save_bytes = (json.dumps(read(work/'combined/cap/lv200-save.json'), ensure_ascii=False, sort_keys=True)+'\n').encode('utf8')
    playable.write_bytes(save_bytes)
    report = dict(worldGraphSha256=graph_digest, commonLv100SaveSha256=checks[100]['saveSha256'],
                  commonLv1To100Seconds=prefix, routes=routes,
                  trialSecondsAdded=round(routes['combined']['lv1To200Seconds']-routes['standard']['lv1To200Seconds'], 2),
                  playableSave=dict(path=playable.relative_to(root).as_posix(), sha256=sha256(save_bytes).hexdigest()),
                  clock='Lua time to the first Lv200 milestone; post-cap hunt tracked separately.')
    output = root/'evidence/hunt-pace-cap-lua.json'
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    return output


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--through', type=int, choices=[row[2] for row in CHECKPOINTS], default=200)
    comparisons = parser.add_mutually_exclusive_group()
    comparisons.add_argument('--compare-stopover', action='store_true')
    comparisons.add_argument('--compare-hunt-trial', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    command = f'python -m tools.standard_replay_report --through {args.through}'
    if args.compare_stopover:
        print(compare_stopover_replays(root))
    elif args.compare_hunt_trial:
        print(compare_hunt_trial_replays(root))
    else:
        print(record_standard_replay(root, command, args.through))
