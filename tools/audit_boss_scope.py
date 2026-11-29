"""Reconcile the reviewed boss roster, playable entries, and current Lua reload."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path

from runtime import ROOT, native, runtime
from savegame import validate_save
from story_scope import suspended_stage_returns


def read(path):
    return json.loads((ROOT/path).read_bytes())


def audit():
    graph = read('content/story-graph.json')
    nodes = {node['id']:node for node in graph['nodes']}
    suspended = suspended_stage_returns(graph)
    catalog = {(row['kind'],row['id']):row for row in read('content/encounters.json')['encounters']}
    reviewed = read('content/encounter-roster-review.json')
    fields = read('content/field-boss-spawns.json')['fieldBosses']
    weekly = read('content/weekly-boss-spawns.json')['weeklyBosses']
    stygian = read('content/stygian-matches.json')['matches']
    legends = [row for row in fields if row['id'].startswith('legend-')]
    normal = [row for row in fields if not row['id'].startswith('legend-')]
    assert {row['id'] for row in normal if not row.get('original')}=={
        key for family in reviewed['normal'] for key in family['rows']}
    assert {row['id'] for row in weekly if not row.get('original')}=={
        key for family in reviewed['weekly'] for key in family['rows']}
    assert set(stygian)=={row['id'] for row in read('content/stygian-encounters.json')['encounters']}
    expected = {('normal',row['id']):row['node'] for row in normal}
    expected.update({('weekly',row['id']):row['node'] for row in weekly})
    expected.update({('stygian','stygian-'+name):row['node'] for name,row in stygian.items()})
    assert set(catalog)==set(expected)
    assert all(catalog[(kind,key)][{'normal':'field','weekly':'weekly','stygian':'stygian'}[kind]+'Node']==node
               and node in nodes for (kind,key),node in expected.items())

    field_views=read('content/field-boss-scenes.json')
    weekly_views=read('content/weekly-opening-parts.json')
    records=read('content/weekly-recorded-scenes.json')
    stygian_records=read('content/stygian-recorded-scenes.json')
    assert set(field_views)=={row['node'] for row in fields if row['node'] not in suspended}
    weekly_nodes={node for row in weekly for node in (row['node'], row.get('innerNode')) if node is not None}
    for node,row in records.items():
        assert row['views'] and set(row['views'])==set(read(row['file'])['frames'])
        assert node in weekly_nodes
    for node,row in stygian_records.items():
        assert row['views'] and set(row['views'])==set(read(row['file'])['frames'])
        assert any(spec['node']==node for spec in stygian.values())
    weekly_ready={row['node'] for row in weekly
                  if weekly_views.get(row['node'],{}).get('views')
                  or (row['node'] in records and (not row.get('innerNode') or row['innerNode'] in records))}
    stygian_ready={row['node'] for row in stygian.values() if row['node'] in stygian_records}

    seed='evidence/remaining-survey-save.json'
    lua,core=runtime()
    state=core.restore(lua.table_from(validate_save(read(seed)),recursive=True),12)
    saved=validate_save(native(core.checkpoint(state)))
    end=saved['endgame']
    clears=dict(field={row['id']:end['bosses'][row['id']]['clears'] for row in fields if row['node'] not in suspended},
                weekly={row['id']: (end['bosses'][row['id']] if row.get('original')
                         else end['weekly'][row['id']+':entry'])['clears'] for row in weekly},
                stygian={name:end['stygian'][name+':normal']['clears'] for name in stygian})
    assert all(count>0 for group in clears.values() for count in group.values())

    quests={q['id']:q for q in graph['quests'] if not q.get('legacyOnly')}
    reports=read('evidence/adventure-roster.json')['currentCommissionReplay']['cases']
    links={('field',b['id']):b for b in normal if not b.get('original')}
    links.update({('weekly',b['id']):b for b in weekly})
    links.update({('stygian',name):b for name,b in stygian.items()})
    assert set(links)=={(row['kind'],row['boss']) for row in reports.values()}
    for quest,row in reports.items():
        assert quests[quest]['kind']=='boss' and row['node']==links[row['kind'],row['boss']]['node']
        assert saved['story']['quests'][quest]['status']=='complete'
    return dict(
        reviewedGameVersion=reviewed['game_version'],
        officialUpdates=['https://genshin.hoyoverse.com/ja/news/detail/167187',
                         'https://genshin.hoyoverse.com/ja/news/detail/167370'],
        reviewedNormalFamilies=len(reviewed['normal']),
        reviewedNormalFights=sum(len(row['rows']) for row in reviewed['normal']),
        reviewedWeeklyFights=len(reviewed['weekly']),
        originalWeeklyFights=sum(bool(row.get('original')) for row in weekly),
        stygianFights=len(stygian),
        scopeCatalogRows=len(expected),
        activeLegends=len(legends),
        luaRestoredSave=dict(file=seed,level=state.progression.level,clears=clears),
        priorCommissionReplays=dict(Counter(row['kind'] for row in reports.values())),
        atlas=dict(activeFieldArenas=len(field_views),weeklyArenasWithBattleViews=sorted(weekly_ready),
                   weeklyArenasWithoutBattleViews=sorted(row['node'] for row in weekly if row['node'] not in weekly_ready),
                   stygianArenasWithBattleViews=sorted(stygian_ready),
                   stygianArenasWithoutBattleViews=sorted(row['node'] for row in stygian.values() if row['node'] not in stygian_ready)),
        suspendedFieldArenas=[row['node'] for row in fields if row['node'] in suspended],
        scope='台帳、Luaでの既存セーブ復元、過去の個別試走記録、M地図の場面を照合。冒険の証の現行リストと全攻撃の実装は別の検証。',
    )


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    result=audit()
    if args.output:
        args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8')
    print(result['priorCommissionReplays'],result['atlas'])
