"""Headless checks of the R564 verification build (packed Lua read back from the GIL, mock UI controls).

usage: verify_maptiers.py <root> <stage> [--base]
root holds <stage>.gil and work/<stage>/work/readback. With --base only the route and level probes run
(on MAPLE_R563_ATLAS) to record the behaviour before the change.
"""
import json
import sys
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'maple-native-r563-companion-defense'))
from roundtrip_check_lib import session

root, stage = Path(sys.argv[1]), sys.argv[2]
base_only = '--base' in sys.argv
with patch.object(Path, 'mkdir', return_value=None):
    ctx, lua, codec, text, H, said = session(stage, root=root)
H.newStory()


def update(n=2):
    for _ in range(n):
        ctx.update(.1)


update()
C = ctx.C
state = lambda: ctx.state()[0]
child = lambda obj, k: obj.GetChild(obj, k)
report = {'stage': stage}

# ---------------------------------------------------------------- routes and level gates
probe = lua.eval('''function(C,s,node,level)
 s.progression.level=level
 C.enterStoryNode(s,node)
 local out={}
 function out.go(dest,x,y)
  local a=s.actors[s.active];a.x=x;a.y=y or 480;a.vy=0
  s.storyNotice=nil
  C.action(s,'story_portal:'..dest)
  return s.story.node,s.storyNotice,s.actors[s.active].x
 end
 function out.fast(dest) s.story.visited[dest]=true;s.storyNotice=nil;C.action(s,'story_fast:'..dest);return s.story.node,s.storyNotice end
 return out
end''')
s = state()
routes = {}
p = probe(C, s, 'mond-road', 1)
routes['街道→風龍の空域 (Lv1)'] = list(p.go('dvalin-sky-arena', 1280))[:2]
p = probe(C, s, 'mond-road', 30)
routes['街道→風龍の空域 (Lv30)'] = list(p.go('dvalin-sky-arena', 1280))[:2]
p = probe(C, s, 'mond-road', 30)
routes['街道→無相の風・挑戦入口'] = list(p.go('anemo-approach', 1200))[:2]
p = probe(C, s, 'mond-wp-8', 1)
routes['岩棚→無相の風・挑戦入口 (Lv1)'] = list(p.go('anemo-approach', 760))
routes['挑戦入口→風鳴りの広場 (Lv1, ボス会場Lv16)'] = list(p.go('anemo-field-basin', 1270))[:2]
p = probe(C, s, 'anemo-approach', 16)
routes['挑戦入口→風鳴りの広場 (Lv16)'] = list(p.go('anemo-field-basin', 1270))[:2]
routes['風鳴りの広場→挑戦入口'] = list(p.go('anemo-approach', 65))[:2]
routes['挑戦入口→岩棚'] = list(p.go('mond-wp-8', 60))
p = probe(C, s, 'sites-hunt-7111', 14)
routes['中央塔周辺→風龍の空域 (Lv14, ボス会場Lv20)'] = list(p.go('dvalin-sky-arena', 2590))[:2]
p = probe(C, s, 'sites-hunt-7111', 20)
routes['中央塔周辺→風龍の空域 (Lv20)'] = list(p.go('dvalin-sky-arena', 2590))
routes['風龍の空域→中央塔周辺'] = list(p.go('sites-hunt-7111', 795))
p = probe(C, s, 'mond-wp-24', 14)
routes['上段回廊→中央塔周辺'] = list(p.go('sites-hunt-7111', 352, 389))[:2]
graph = json.load(open(HERE / 'work/base/graph.json', encoding='utf-8'))
exit_x = {(n['id'], e['to']): e['x'] for n in graph['nodes'] for e in n.get('exits', [])}
p = probe(C, s, 'mond-border', 1)
routes['国境の道→璃月・北の入口 (Lv1, 行き先Lv20)'] = list(p.go('liyue-entry', exit_x[('mond-border', 'liyue-entry')]))[:2]
p = probe(C, s, 'mond-town', 1)
routes['ワープ：城門広場→西の遺跡の上段回廊 (Lv1, 行き先Lv14, 訪問済み)'] = list(p.fast('mond-wp-24'))
p = probe(C, s, 'mond-town', 1)
routes['ワープ：城門広場→未訪問の地点'] = list(lua.eval("function(C,s) s.story.visited['mond-wp-26']=nil;s.storyNotice=nil;C.action(s,'story_fast:mond-wp-26');return s.story.node,s.storyNotice end")(C, s))
report['routes'] = routes

if not base_only:
    expect = {
        '街道→風龍の空域 (Lv30)': 'mond-road', '街道→無相の風・挑戦入口': 'mond-road',
        '岩棚→無相の風・挑戦入口 (Lv1)': 'anemo-approach', '挑戦入口→風鳴りの広場 (Lv1, ボス会場Lv16)': 'anemo-approach',
        '挑戦入口→風鳴りの広場 (Lv16)': 'anemo-field-basin', '風鳴りの広場→挑戦入口': 'anemo-approach',
        '挑戦入口→岩棚': 'mond-wp-8', '中央塔周辺→風龍の空域 (Lv14, ボス会場Lv20)': 'sites-hunt-7111',
        '中央塔周辺→風龍の空域 (Lv20)': 'dvalin-sky-arena', '風龍の空域→中央塔周辺': 'sites-hunt-7111',
        '上段回廊→中央塔周辺': 'sites-hunt-7111'}
    for name, node in expect.items():
        assert routes[name][0] == node, (name, routes[name])
    assert routes['岩棚→無相の風・挑戦入口 (Lv1)'][2] == 60 and routes['挑戦入口→岩棚'][2] == 760
    assert routes['中央塔周辺→風龍の空域 (Lv20)'][2] == 772 and routes['風龍の空域→中央塔周辺'][2] == 2590
    assert routes['中央塔周辺→風龍の空域 (Lv14, ボス会場Lv20)'][1] == '必要レベル 20 に達していません。'
    assert routes['国境の道→璃月・北の入口 (Lv1, 行き先Lv20)'][0] == 'liyue-entry'
    assert routes['ワープ：城門広場→西の遺跡の上段回廊 (Lv1, 行き先Lv14, 訪問済み)'][0] == 'mond-wp-24'
    assert routes['ワープ：城門広場→未訪問の地点'][0] == 'mond-town'
print(json.dumps(routes, ensure_ascii=False, indent=1))

if base_only:
    (HERE / 'evidence').mkdir(exist_ok=True)
    (HERE / 'evidence' / f'{stage}-routes-before.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    sys.exit(0)

# ---------------------------------------------------------------- three-tier atlas
geo = json.load(open(HERE / 'work/atlas/geo-tiers.json', encoding='utf-8'))
lua.execute("function __node(C,s,node,level) s.progression.level=level;C.enterStoryNode(s,node) end")
lua.globals().__node(C, s, 'mond-town', 1)
lua.eval("function(s) for k in pairs(s.story.visited) do s.story.visited[k]=nil end s.story.visited['mond-town']=true;s.story.visited['mond-wp-8']=true;s.story.visited['mond-wp-12']=true end")(s)
update()
a = ctx.hud.Atlas
child(ctx.hud.Mini, 'Map').click()
update()
assert a.visible and ctx.hud.region == 0


def width(text):
    return sum(9.5 if ord(ch) < 128 else 18 for ch in text)


def rows():
    out = []
    for i in range(1, 9):
        row = child(a, 'Realm' + str(i))
        if row.visible:
            label = child(row, 'Label')
            assert label.fontSize in (12, 15)
            assert width(label.text) * label.fontSize / 15 <= 320, (label.text, label.fontSize)
            out.append(label.text)
    return out


def tags():
    out = []
    for i in range(1, 9):
        mark = child(a, 'WorldPin' + str(i))
        if mark.visible:
            label = child(mark, 'Label')
            assert -580 + 40 <= mark.x <= -580 + 846 - 40 and 252 - 445 + 12 <= mark.y <= 252 - 12, (label.text, mark.x, mark.y)
            assert width(label.text) * label.fontSize / 15 <= 96, (label.text, label.fontSize)
            out.append((label.text, round(mark.x, 1), round(mark.y, 1)))
    for i, p in enumerate(out):
        for q in out[i + 1:]:
            assert abs(p[1] - q[1]) >= 96 or abs(p[2] - q[2]) >= 33, ('tags overlap', p, q)
    return out


def drawn(index):
    g = geo[str(index)]
    assert ctx.hud.usedTiles <= 4508
    for i, p in enumerate(g['pins'], 1):
        pin = child(a, 'Pin' + str(i))
        assert pin.visible and abs(pin.x - (-580 + p[0] * 4.7)) < .01 and abs(pin.y - (252 - p[1] * 4.45)) < .01
        assert -580 <= pin.x <= -580 + 846 and 252 - 445 <= pin.y <= 252
    assert not child(a, 'Pin' + str(len(g['pins']) + 1)).visible if len(g['pins']) < 199 else True


atlas = {'world': {'area': child(a, 'Area').text, 'rows': rows(), 'tags': tags(), 'place': child(a, 'Place').text}}
assert len(atlas['world']['rows']) == 8 and len(atlas['world']['tags']) == 8
assert not child(a, 'Home').visible and not child(a, 'West').visible and not child(a, 'Gate1').visible
assert atlas['world']['rows'][0].startswith('現在地　モンド　Lv.1–20　訪問 3/68'), atlas['world']['rows'][0]
drawn(0)
maps_seen, warp_rows = 0, 0
nations = {}
for k in range(1, 9):
    child(a, 'Realm' + str(k)).click()
    update()
    g = geo[str(k)]
    assert ctx.hud.region == k
    drawn(k)
    maps_seen += 1
    assert child(a, 'Home').visible and child(child(a, 'Home'), 'Label').text == '← 全体図'
    assert child(child(a, 'West'), 'Label').text == '前の国'
    gates = [child(child(a, 'Gate' + str(i)), 'Label').text for i in range(1, 4) if child(a, 'Gate' + str(i)).visible]
    spots = [(child(a, 'Gate' + str(i)).x, child(a, 'Gate' + str(i)).y) for i in range(1, len(gates) + 1)]
    assert len(gates) == len(g['gates']) and len(set(spots)) == len(spots)
    assert all(abs(p[1] - q[1]) >= 38 for i, p in enumerate(spots) for q in spots[i + 1:]), spots
    entry = {'area': child(a, 'Area').text, 'gates': gates, 'pages': [], 'areas': {}}
    per = 7 if len(g['areas']) > 8 else 8
    pages = -(-len(g['areas']) // per)
    listed = []
    for page in range(pages):
        entry['pages'].append({'rows': rows(), 'tags': tags()})
        listed += entry['pages'][-1]['rows'][:-1] if pages > 1 else entry['pages'][-1]['rows']
        if pages > 1:
            child(a, 'Realm8').click()
            update()
    assert len(listed) == len(g['areas']), (listed, g['areas'])
    for n, area in enumerate(g['areas']):
        for _ in range(n // per):
            child(a, 'Realm8').click()
            update()
        child(a, 'Realm' + str(n % per + 1)).click()
        update()
        assert ctx.hud.region == area[1], (area, ctx.hud.region)
        sub = geo[str(area[1])]
        drawn(area[1])
        maps_seen += 1
        head = child(a, 'Area').text
        assert head.startswith('旅路の地図　｜　' + geo['0']['areas'][k - 1][0] + ' → ' + sub['name']), head
        assert child(child(a, 'Home'), 'Label').text == '← 国の地図' and child(child(a, 'West'), 'Label').text == '前の地域'
        assert not child(a, 'Gate1').visible
        warp = [p for p in sub['pins'] if p[7]]
        sub_per = 7 if len(warp) > 8 else 8
        sub_pages = max(1, -(-len(warp) // sub_per))
        names = []
        for page in range(sub_pages):
            shown = rows()
            tagged = tags()
            body = shown[:-1] if sub_pages > 1 else shown
            assert len(tagged) == len(body), (sub['name'], page, shown, tagged)
            names += body
            if sub_pages > 1:
                assert shown[-1].startswith('次の7件 →'), shown
                child(a, 'Realm8').click()
                update()
        assert len(names) == len(warp), (sub['name'], len(names), len(warp))
        warp_rows += len(names)
        entry['areas'][sub['name']] = {'area': head, 'warpPoints': len(warp), 'firstPage': names[:8]}
        # one step up returns to the nation
        child(a, 'Home').click()
        update()
        assert ctx.hud.region == k
    # previous / next nation wraps through all eight
    child(a, 'East').click()
    update()
    assert ctx.hud.region == k % 8 + 1
    child(a, 'West').click()
    update()
    assert ctx.hud.region == k
    child(a, 'Home').click()
    update()
    assert ctx.hud.region == 0
    nations[geo[str(k)]['name']] = entry
atlas['nations'] = nations
assert maps_seen == len(geo) - 1, maps_seen

# Gate button, sibling areas, picking a warp point and travelling to it.
child(a, 'Realm1').click(); update()
child(a, 'Gate1').click(); update()
assert ctx.hud.region == 2
child(a, 'Home').click(); update()
child(a, 'Realm1').click(); update()
child(a, 'Realm' + str([x[0] for x in geo['1']['areas']].index('星落ちの谷') + 1)).click(); update()
first = ctx.hud.region
seen = []
for _ in range(len(geo['1']['areas'])):
    seen.append(ctx.hud.region)
    child(a, 'East').click(); update()
ring = [x[1] for x in geo['1']['areas']]
assert ctx.hud.region == first and seen == ring[ring.index(first):] + ring[:ring.index(first)], seen
listing = rows()
target = next(i for i, t in enumerate(listing, 1) if '北の湖の岩棚' in t)
assert '未到達' not in listing[target - 1] and any('未到達' in t for t in listing)
unvisited = next(i for i, t in enumerate(listing, 1) if '未到達' in t)
assert not child(a, 'Travel').visible
child(a, 'Realm' + str(unvisited)).click(); update()
assert child(a, 'Travel').visible
child(a, 'Travel').click(); update()
assert state().story.node == 'mond-town' and a.visible
atlas['travelRefused'] = child(a, 'Place').text
assert 'まだ発見していません' in atlas['travelRefused'] or '到達済み' in atlas['travelRefused'], atlas['travelRefused']
child(a, 'WorldPin' + str(target)).click(); update()
atlas['picked'] = child(a, 'Place').text
assert atlas['picked'].startswith('モンド・北の湖の岩棚　Lv.9') and '無相の風・挑戦入口' in json.dumps(geo[str(first)]['pins'], ensure_ascii=False)
child(a, 'Travel').click(); update()
assert state().story.node == 'mond-wp-8' and not a.visible
child(ctx.hud.Mini, 'Map').click(); update()
assert ctx.hud.region == 0 and rows()[0].startswith('現在地　モンド')
child(a, 'Realm1').click(); update()
assert any(r.startswith('現在地　星落ちの谷') for r in rows()) and sum(r.startswith('現在地') for r in rows()) == 1, rows()
child(a, 'ExitAtlas').click(); update()
assert not a.visible
atlas['mapsOpened'] = maps_seen + 1
atlas['warpRowsListed'] = warp_rows
report['atlas'] = atlas
(HERE / 'evidence').mkdir(exist_ok=True)
(HERE / 'evidence' / f'{stage}-headless.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
print(f'PASS: routes and level gates; {maps_seen + 1} maps opened through world -> nation -> area, {warp_rows} warp rows listed, '
      'tags inside the map and apart, one-step-up and sibling buttons, refused and accepted travel.')
