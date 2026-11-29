"""Compare the regional side quest replay with its previously measured standard route."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from tools.regional_side_replay import REGIONAL_SIDES

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'work' / 'campaign-all-regional-sides'
STANDARD_RECORD = ROOT / 'evidence' / 'standard-campaign-field-studio-20261129.json'


def read(path):
    return json.loads(path.read_bytes())


def reports(save):
    return {id for id, row in save['story']['quests'].items() if row['status'] == 'complete'}


def summarize(standard_save, output, *, browser):
    previous = read(STANDARD_RECORD)
    manifest = read(RUN / 'evidence' / 'standard-campaign-checkpoints.json')
    graph = (ROOT / 'content/story-graph.json').read_bytes()
    assert previous['worldGraphSha256Lf'] == sha256(graph.replace(b'\r\n', b'\n')).hexdigest()
    assert manifest['worldGraphSha256'] == sha256(graph).hexdigest()
    assert manifest['profile'] == 'standard' and manifest['startLevel'] == 1
    source = standard_save.read_bytes()
    assert sha256(source).hexdigest() == previous['checkpoints'][-1]['saveSha256']
    baseline_reports = reports(json.loads(source))
    checkpoints = manifest['checkpoints']
    before, after = set(), baseline_reports
    for checkpoint in checkpoints:
        path = ROOT / checkpoint['saveFile']
        raw = path.read_bytes()
        assert sha256(raw).hexdigest() == checkpoint['saveSha256']
        after = reports(json.loads(raw))
        assert before <= after and len(after) == checkpoint['completedQuests']
        before = after
    assert checkpoints[-1]['level'] == 200 and len(checkpoints) == 9
    assert all(b['sourceSha256'] == a['saveSha256'] for a, b in zip(checkpoints, checkpoints[1:]))

    design = read(ROOT / 'content' / 'coverage.json')['quest_design_links']['runtime_id_by_design_id']
    main = {v for k, v in design.items() if k.split('-')[-1].startswith('M')}
    sides = {v for k, v in design.items() if k.split('-')[-1].startswith('S')}
    added_reports = set().union(*REGIONAL_SIDES.values())
    assert (len(main), len(sides), len(added_reports)) == (24, 40, 14)
    assert baseline_reports <= after and after - baseline_reports == sides - baseline_reports == added_reports
    assert main | sides <= after

    time_fields = ('replaySeconds', 'huntSeconds', 'otherRouteSeconds', 'huntKills')
    bands = []
    for i, (old, new) in enumerate(zip(previous['bands'], manifest['pace']['bands'], strict=True)):
        assert (old['fromLevel'], old['toLevel']) == (new['fromLevel'], new['toLevel'])
        change = {key: round(new[key] - old[key], 2) for key in time_fields}
        band = {k:new[k] for k in ('fromLevel', 'toLevel', *time_fields)}
        band.update(standard={k:old[k] for k in time_fields}, change=change)
        region = checkpoints[min(i, len(checkpoints)-1)]['segment']
        if region in REGIONAL_SIDES:
            detail = read(RUN / 'evidence' / f'{region}-regional-sides.json')
            actual = tuple(q['quest'] for q in detail['quests'])
            assert detail['restoredReports'] and detail['partyWipes'] == 0 and actual == REGIONAL_SIDES[region]
            assert all(old['fromLevel'] <= q['fromLevel'] <= q['atReportLevel'] < old['toLevel']
                       for q in detail['quests'])
            band['regionalSideReplay'] = detail
        bands.append(band)

    total = manifest['pace']['totals']
    prior = previous['standardPace']
    delta = {key: round(total[key] - prior[key], 2) for key in time_fields}
    quest_seconds = round(sum(band['regionalSideReplay']['routeSeconds']
                              for band in bands if 'regionalSideReplay' in band), 2)
    cap = read(RUN / 'evidence' / 'cap-fresh-route.json')
    assert cap['partyWipes'] == 0 and cap['cap']['restored']
    assert all(read(RUN / 'evidence' / f"{cp['segment']}-fresh-route.json").get('partyWipes', 0) == 0
               for cp in checkpoints)
    doc = dict(
        gameplayBase=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        baseline=STANDARD_RECORD.relative_to(ROOT).as_posix(), graphSha256Lf=previous['worldGraphSha256Lf'],
        command=manifest['command'], checkpoints=checkpoints, standard={key:prior[key] for key in time_fields},
        allRegionalSides={key:total[key] for key in time_fields}, change=delta, bands=bands,
        addedSideQuestSeconds=quest_seconds, standardReports=len(baseline_reports), allSideRouteReports=len(after),
        regionalMain=len(main), regionalSide=len(sides), partyWipes=cap['partyWipes'],
        capPostVictoryHunt=cap['cap'],
        clock='Lua simulation time, scripted normal input, built-in automatic combat for hunting. Reading and player decisions are outside the clock.',
    )
    if browser:
        reloads = read(RUN / 'checkpoint-reloads.json')
        cap_browser = read(RUN / 'evidence' / 'cap-fresh-route-browser.json')
        keys = ('level', 'arrival', 'saveSha256', 'completedQuests')
        assert all(all(a[k]==b[k] for k in keys)
                   for a, b in zip(checkpoints, reloads['checkpoints'], strict=True))
        assert not reloads['errors'] and not cap_browser['errors']
        assert cap_browser['sourceSha256'] == checkpoints[-1]['saveSha256']
        assert cap_browser['chapterReports'] == 64 and cap_browser['completedQuests'] == len(after)
        assert cap_browser['gameSaveReload'] and cap_browser['inventoryAndQuestsRestored']
        assert cap_browser['addedExp'] > 0 and len(cap_browser['route']) == 9
        chase = read(RUN / 'mond-return-box-browser.json')
        opening = RUN / 'work' / 'mondstadt-fresh-route' / 'lv18-save.json'
        assert chase['sourceSha256'] == sha256(opening.read_bytes()).hexdigest()
        assert chase['fromLevel'] == 18 and not chase['errors']
        assert chase['foundAllClues'] and chase['returnedBook'] and chase['archiveAfterReload']
        assert chase['followedBox'] and chase['foughtWithNormalAttack']
        assert chase['commands']['light'] < chase['commands']['standard']
        doc.update(chromeCheckpointReloads=reloads, chromeCapRoute=cap_browser, chromeReturnBox=chase)

    output.write_text(json.dumps(doc, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print(json.dumps({key:doc[key] for key in ('standard', 'allRegionalSides', 'change',
          'addedSideQuestSeconds', 'standardReports', 'allSideRouteReports')}, ensure_ascii=False))


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--standard-save', type=Path, default=ROOT/'work/cap-fresh-route/lv200-save.json')
    parser.add_argument('--output', type=Path, default=RUN/'comparison.json')
    parser.add_argument('--browser', action='store_true')
    args = parser.parse_args()
    summarize(args.standard_save, args.output, browser=args.browser)
