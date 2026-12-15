"""Full headless verification of MAPLE_R566_POLISHED.gil."""
import io
import json
import sys
from pathlib import Path
from unittest.mock import patch

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

R564 = Path(r'c:\Users\tacky\Documents\genshin\outputs\maple-native-r564-map-tiers')
OUT = Path(r'c:\Users\tacky\Documents\genshin\outputs\maple-native-r566-polished')
sys.path.insert(0, str(R564.parent / 'maple-native-r563-companion-defense'))
from roundtrip_check_lib import session

with patch.object(Path, 'mkdir', return_value=None):
    ctx, lua, codec, text, H, said = session('MAPLE_R566_POLISHED', root=OUT)

# --- 1. Lazy decode check BEFORE opening map ---
count_decoded = lua.eval("function(t) local n=0 for _ in pairs(t) do n=n+1 end return n end")
boot_decoded = count_decoded(ctx.geo)
assert boot_decoded == 0, f'Expected 0 decoded geo pages at boot, got {boot_decoded}'
print(f'PASS [Lazy Boot]: {boot_decoded}/83 geo pages decoded at boot (zero eager spike).')

# --- 2. Premature save ACK guard ---
H.newStory()
for _ in range(5):
    ctx.update(.1)
C = ctx.C
state = lambda: ctx.state()[0]
child = lambda obj, k: obj.GetChild(obj, k)

lua.eval("function(C,s) s.progression.level=5; C.enterStoryNode(s,'mond-wp-8') end")(C, state())
sent_partial = False
for _ in range(40):
    ctx.update(.2)
    parts, n = H.stored(1)
    if 0 < n < 9:
        sent_partial = True
        H.ack(1)
        break
assert sent_partial
completed = False
for _ in range(60):
    ctx.update(.2)
    parts, n = H.stored(1)
    if parts:
        completed = True
        H.ack(1)
        ctx.update(.2)
        break
assert completed
print('PASS [Save Premature ACK]: partial ACK ignored; all 9 fragments completed.')

# --- 3. Routes, level gates, Tunigi desert-only, Frostmoon relocation ---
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
p = probe(C, s, 'mond-road', 30)
assert p.go('dvalin-sky-arena', 1280)[0] == 'mond-road'
assert p.go('anemo-approach', 1200)[0] == 'mond-road'
p = probe(C, s, 'mond-wp-8', 1)
assert p.go('anemo-approach', 760)[0] == 'anemo-approach'
assert p.go('anemo-field-basin', 1270)[0] == 'anemo-approach'
p = probe(C, s, 'anemo-approach', 16)
assert p.go('anemo-field-basin', 1270)[0] == 'anemo-field-basin'
assert p.go('anemo-approach', 65)[0] == 'anemo-approach'
assert p.go('mond-wp-8', 60)[0] == 'mond-wp-8'
p = probe(C, s, 'sites-hunt-7111', 14)
assert p.go('dvalin-sky-arena', 2590)[0] == 'sites-hunt-7111'
p = probe(C, s, 'sites-hunt-7111', 20)
assert p.go('dvalin-sky-arena', 2590)[0] == 'dvalin-sky-arena'
assert p.go('sites-hunt-7111', 795)[0] == 'sites-hunt-7111'

graph = json.load(open(R564 / 'work/base/graph.json', encoding='utf-8'))
exit_x = {(n['id'], e['to']): e['x'] for n in graph['nodes'] for e in n.get('exits', [])}
p = probe(C, s, 'mond-border', 1)
lua.eval("function(s) s.story.visited['liyue-entry']=true end")(s)
assert p.go('liyue-entry', exit_x[('mond-border', 'liyue-entry')])[0] == 'liyue-entry'
p = probe(C, s, 'mond-town', 1)
assert p.fast('mond-wp-24')[0] == 'mond-wp-24'

# Tunigi desert-only
p = probe(C, s, 'sumeru-field', 200)
assert p.go('tunigi-camp', 720)[0] == 'sumeru-field', 'sumeru-field should not connect to tunigi-camp'
# Frostmoon relocation
p = probe(C, s, 'nod-field', 200)
assert p.go('nod-special-camp', 720)[0] == 'nod-field'
p = probe(C, s, 'frostmoon-camp', 200)
assert p.go('nod-special-camp', 560)[0] == 'nod-special-camp'
assert p.go('frostmoon-camp', 60)[0] == 'frostmoon-camp'
print('PASS [Routes, Level Gates, Tunigi Desert-Only, Frostmoon Relocation].')

# --- 4. Lazy decode on World & Nation open + full 83-map sweep with 0 tag overlaps ---
def update(n=2):
    for _ in range(n):
        ctx.update(.1)

lua.execute("function __node(C,s,node,level) s.progression.level=level;C.enterStoryNode(s,node) end")
lua.globals().__node(C, s, 'mond-town', 1)
lua.eval("function(s) for k in pairs(s.story.visited) do s.story.visited[k]=nil end s.story.visited['mond-town']=true;s.story.visited['mond-wp-8']=true;s.story.visited['mond-wp-12']=true end")(s)
update()
a = ctx.hud.Atlas
child(ctx.hud.Mini, 'Map').click()
update()
assert a.visible and ctx.hud.region == 0
world_decoded = count_decoded(ctx.geo)
assert world_decoded == 1, f'Expected only 1 page (world) decoded on map open, got {world_decoded}'
print(f'PASS [Lazy World Open]: {world_decoded}/83 geo page decoded when viewing World map.')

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

def tags(ctx_label=''):
    out = []
    for i in range(1, 9):
        mark = child(a, 'WorldPin' + str(i))
        if mark.visible:
            label = child(mark, 'Label')
            assert -580 + 40 <= mark.x <= -580 + 846 - 40 and 252 - 445 + 12 <= mark.y <= 252 - 12, (ctx_label, label.text, mark.x, mark.y)
            assert width(label.text) * label.fontSize / 15 <= 96, (ctx_label, label.text, label.fontSize)
            out.append((label.text, round(mark.x, 1), round(mark.y, 1)))
    for i, p in enumerate(out):
        for q2 in out[i + 1:]:
            assert abs(p[1] - q2[1]) >= 96 or abs(p[2] - q2[2]) >= 33, ('tags overlap', ctx_label, p, q2)
    return out

def drawn(index):
    g = ctx.geo[index]
    assert ctx.hud.usedTiles <= 4508
    pins = list(g.pins.values())
    for i, p in enumerate(pins, 1):
        pin = child(a, 'Pin' + str(i))
        assert pin.visible and abs(pin.x - (-580 + p[1] * 4.7)) < .01 and abs(pin.y - (252 - p[2] * 4.45)) < .01
        assert -580 <= pin.x <= -580 + 846 and 252 - 445 <= pin.y <= 252
    if len(pins) < 199:
        assert not child(a, 'Pin' + str(len(pins) + 1)).visible

assert len(rows()) == 8 and len(tags('world')) == 8
assert rows()[0].startswith('現在地　モンド　Lv.1–20　訪問 3/68'), rows()[0]
drawn(0)
maps_seen = 0
warp_rows = 0
child_pages_seen = 0

for k in range(1, 9):
    child(a, 'Realm' + str(k)).click()
    update()
    if k == 1:
        assert count_decoded(ctx.geo) == 2, f'Expected only 2 pages decoded after Mondstadt open, got {count_decoded(ctx.geo)}'
        print('PASS [Lazy Nation Open]: only 2/83 pages decoded after opening Mondstadt.')
    g = ctx.geo[k]
    assert ctx.hud.region == k
    drawn(k)
    maps_seen += 1
    assert child(a, 'Home').visible and child(child(a, 'Home'), 'Label').text == '← 全体図'
    areas = list(g.areas.values())
    per = 7 if len(areas) > 8 else 8
    pages = -(-len(areas) // per)
    listed = []
    for page in range(pages):
        r = rows()
        tags(f'nation[{k}] p{page}')
        listed += r[:-1] if pages > 1 else r
        if pages > 1:
            child(a, 'Realm8').click()
            update()
    assert len(listed) == len(areas)
    for n, area in enumerate(areas):
        for _ in range(n // per):
            child(a, 'Realm8').click()
            update()
        child(a, 'Realm' + str(n % per + 1)).click()
        update()
        area_idx = int(area[2])
        assert ctx.hud.region == area_idx
        sub = ctx.geo[area_idx]
        drawn(area_idx)
        maps_seen += 1
        sub_child = sub.child
        pins = list(sub.pins.values())
        warp = [p for p in pins if p[8] and p[8] != '']
        total = len(warp) + (1 if sub_child else 0)
        sub_per = 7 if total > 8 else 8
        sub_pages = max(1, -(-total // sub_per))
        names = []
        for page in range(sub_pages):
            shown = rows()
            tagged = tags(f'geo[{area_idx}]({sub.name}) p{page}')
            body = shown[:-1] if sub_pages > 1 else shown
            untagged = 1 if (sub_child and page == 0) else 0
            assert len(tagged) == len(body) - untagged, (sub.name, page, shown, tagged)
            names += body
            if sub_pages > 1:
                assert shown[-1].startswith('次の7件 →'), shown
                child(a, 'Realm8').click()
                update()
        assert len(names) == total
        warp_rows += len(warp)
        if sub_child:
            kid = int(sub_child[2])
            inner = ctx.geo[kid]
            assert names[0].startswith(sub_child[1]) and '未到達' not in names[0]
            assert int(inner.higher) == area_idx
            child(a, 'Realm1').click()
            update()
            assert ctx.hud.region == kid
            drawn(kid)
            maps_seen += 1
            child_pages_seen += 1
            assert child(child(a, 'Home'), 'Label').text == '← 霜月の地図'
            assert not child(a, 'Gate1').visible and not child(a, 'Travel').visible
            assert not child(a, 'West').visible and not child(a, 'East').visible
            picked = 0
            for page in range(2):
                shown = rows()
                tags(f'geo[{kid}]({inner.name}) p{page}')
                for i in range(1, len(shown)):
                    child(a, 'Realm' + str(i)).click()
                    update()
                    assert not child(a, 'Travel').visible
                    child(a, 'Travel').click()
                    update()
                    assert state().story.node == 'mond-town' and a.visible and ctx.hud.region == kid
                    picked += 1
                child(a, 'Realm8').click()
                update()
            assert picked == 12
            child(a, 'Home').click()
            update()
            assert ctx.hud.region == area_idx and not child(a, 'Travel').visible
        child(a, 'Home').click()
        update()
        assert ctx.hud.region == k
    child(a, 'Home').click()
    update()
    assert ctx.hud.region == 0

assert maps_seen == 82 and child_pages_seen == 1 and count_decoded(ctx.geo) == 83
print(f'PASS [83-Map Atlas + Zero Overlaps]: 83/83 maps opened, {warp_rows} warp rows, 0 tag overlaps across all 83 maps!')

# --- 5. R566 polish checks: zero working titles & clean Starfell/Avidya Lv ranges ---
bad_markers = ('（週ボス試作）', '（仮配置）', '（試作）', '（仮構造）', '月映りの庭（仮）', '付近の港（仮）', '特別地域（仮）')
for i in range(1, len(ctx.refs[78].nodes) + 1):
    n = ctx.refs[78].nodes[i]
    for bm in bad_markers:
        assert bm not in str(n.name) and bm not in str(n.region), (n.id, n.name, n.region)
for i in range(1, len(ctx.refs[78].quests) + 1):
    qu = ctx.refs[78].quests[i]
    for bm in bad_markers:
        assert bm not in str(qu.name), (qu.id, qu.name)
for k in range(83):
    g = ctx.geo[k]
    for bm in bad_markers:
        assert bm not in str(g.name), (k, g.name)
    for j in range(1, len(g.pins) + 1):
        for bm in bad_markers:
            assert bm not in str(g.pins[j][3]), (k, g.pins[j][3])
assert int(ctx.geo[28].lo) == 1 and int(ctx.geo[28].hi) == 16, (ctx.geo[28].lo, ctx.geo[28].hi)
assert int(ctx.geo[45].lo) == 60 and int(ctx.geo[45].hi) == 79, (ctx.geo[45].lo, ctx.geo[45].hi)
print('PASS [R566 Polish]: 0 working titles across 1528 nodes/quests/83 maps; Starfell=Lv.1-16, Avidya=Lv.60-79.')