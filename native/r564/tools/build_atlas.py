"""Three-tier atlas data: world -> 8 nations -> areas / islands (plus the 16 existing side regions).

usage: build_atlas.py <base geo.json> <patched graph.json> <out dir>
Writes geo-tiers.json (all ctx.geo entries, 0..N), checks.json and preview PNGs.
Entry format (ctx.geo[i]): rows, palette, pins, name, w, h as before, plus
  tier (0 world, 1 nation, 2 area), parent, lo, hi, areas (list rows of the tier below), gates.
Pins keep [x, y, name, node, roads, level, enemies] and gain [8] = kind: 'h' hub, 's' statue, 'w' waypoint, ''.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atlas_art as A

LAB = Path(__file__).resolve().parents[3]
base = json.load(open(sys.argv[1], encoding='utf-8'))
graph = json.load(open(sys.argv[2], encoding='utf-8'))
OUT = Path(sys.argv[3])
(OUT / 'preview').mkdir(parents=True, exist_ok=True)
nodes = {n['id']: n for n in graph['nodes']}
catalog = {n['id']: n for n in json.load(open(LAB / 'content/map-catalog.json', encoding='utf-8'))['nodes']}
design_names = {}
for path in (LAB / 'design/world/placements').glob('*.json'):
    for f in json.load(open(path, encoding='utf-8')).get('fields', []):
        design_names[f['field_id']] = f['name']

NATIONS = {
    1: ('モンド', ['星落ちの谷', '風唸りの丘', '蒼風の高地', '明冠山地']),
    2: ('璃月', ['碧水の原', '瓊璣野', '珉林', '雲来の海', '璃沙郊', '層岩巨淵']),
    3: ('稲妻', ['鳴神島', '神無塚', 'ヤシオリ島', '海祇島', 'セイライ島', '鶴観']),
    4: ('スメール', ['スメールの森林', '砂漠南部', 'ハドラマヴェス砂漠', '砂漠北西部']),
    5: ('フォンテーヌ', ['フォンテーヌ廷', 'フォンテーヌ湖', 'フォンテーヌ北部', 'フォンテーヌ東部', 'フォンテーヌ南部', 'ノストイ地区']),
    6: ('ナタ', ['万火のほとぎ周辺', 'テケメカンの谷', 'トヤック源泉地', 'クァワカン断崖周辺', 'アトクパンの大地', 'のびのびリゾート']),
    7: ('ナド・クライ', ['レンポ島', 'ヒーシ島', 'パハ島周辺', '北部沿岸', '北部高地', '北東の円環島']),
    8: ('スネージナヤ', ['南西雪原', '南東の氷壁', '雪の町と白虹峠', '北の氷塔', '東部の雪原と工業区', '東端の城壁']),
}
# Mondstadt and Liyue waypoints carry no area prefix; their design names (placements) name the place.
PLACE_AREA = {
    1: {'星落ちの谷': ['モンド城', '城門', '星落とし', '始まりの浜辺', '望風', '千風', '囁き'],
        '風唸りの丘': ['風立ち', '鷹飛び', '誓いの岬', 'ダダウパ'],
        '蒼風の高地': ['清泉町', 'アカツキ', '奔狼領'],
        '明冠山地': ['風龍廃墟', '明冠']},
    2: {'碧水の原': ['石門', '望舒', '軽策', '碧水', '荻花', '無妄'],
        '瓊璣野': ['帰離原', '明蘊', '瑶光'],
        '珉林': ['華光', '琥牢', '絶雲', '翠玦', '奥蔵', '南天門', '慶雲'],
        '雲来の海': ['璃月港', '孤雲閣', '港'],
        '璃沙郊': ['天衡', '璃沙', '霊矩', '遁玉', '青墟'],
        '層岩巨淵': ['層岩']},
}
SIDE_PARENT = {9: 1, 14: 1, 18: 1, 10: 2, 21: 2, 11: 3, 12: 4, 19: 4, 13: 5, 20: 5, 15: 6, 22: 6, 23: 6, 24: 7, 17: 8}
LEVELS = {1: (1, 20), 2: (20, 40), 3: (40, 60), 4: (60, 80), 5: (80, 100), 6: (100, 120), 7: (120, 140),
          8: (140, 160), 9: (40, 55), 10: (75, 90), 11: (90, 105), 12: (110, 125), 13: (140, 155),
          14: (155, 170), 15: (165, 180), 16: (175, 190), 17: (190, 200), 18: (25, 35), 19: (65, 75),
          20: (85, 95), 21: (35, 50), 22: (115, 130), 23: (165, 180), 24: (175, 190)}
SIDE_HEAD = {17: {'東部の雪原と工業区': 'ノヴォキッチェヴ', 'ノヴォキッチェヴ（仮構造）': 'ノヴォキッチェヴ'},
             12: {'砂漠北西部': '荒石の蒼漠'}}
SIDE_NAMES = {9: 'ドラゴンスパイン', 10: '沈玉の谷', 11: '淵下宮', 12: 'トゥニギの黒淵', 13: '往日の海',
              14: '風止みの山', 15: 'オシカ・ナタ', 16: 'ナド・クライ特別地域', 17: 'ノヴォキッチェヴ',
              18: '金リンゴ群島', 19: 'ヴェルーリヤ・ミラージュ', 20: 'シムランカ', 21: '層岩巨淵・地下鉱区',
              22: '古の聖山', 23: '空の神殿', 24: '霜月'}
# Side areas on the Teyvat sheet, redrawn from the official tiles: index -> least width of the view.
REDRAW = {9: 1150, 10: 1500, 12: 700, 14: 1150, 15: 1150, 17: 1500}
NEIGHBOURS = {1: [2], 2: [1, 3, 4], 3: [2, 4], 4: [2, 5, 6], 5: [4, 6], 6: [5, 7, 4], 7: [6, 8], 8: [7]}
ALIAS = {'アシャヴァンレルム': 'アシャヴァン', 'ファラクケルトの園': 'ファラクケルト', 'ハドラマヴェス砂漠': 'ハドラマヴェス', 'スメールの森林': '森林', 'フォンテーヌ運動エネルギー工学科学研究院地区': '研究院地区', 'エリニュス山林地区': 'エリニュス', 'フォンテーヌ廷地区': 'フォンテーヌ廷', 'テスカテペトン山脈': 'テスカテペトン', 'フォンテーヌ湖': '湖', 'フォンテーヌ北部': '北部',
         'フォンテーヌ東部': '東部', 'フォンテーヌ南部': '南部', '万火のほとぎ周辺': '万火のほとぎ', 'クァワカン断崖周辺': 'クァワカン',
         'アトクパンの大地': 'アトクパン', 'トヤック源泉地': 'トヤック', 'テケメカンの谷': 'テケメカン', 'のびのびリゾート': 'リゾート',
         '北東の円環島': '円環島', '東部の雪原と工業区': '東部工業区', '雪の町と白虹峠': '雪の町', 'パハ島周辺': 'パハ島'}


def tag_places(pins):
    """p[9]: where the name tag of each warp point sits (cells), page by page as the list shows them."""
    warp = [p for p in pins if p[7]]
    per = 7 if len(warp) > 8 else 8
    for start in range(0, len(warp), per):
        group = warp[start:start + per]
        spots = [[p[0], p[1] - 5.5] for p in group]
        for _ in range(80):
            moved = False
            for i in range(len(spots)):
                for j in range(i + 1, len(spots)):
                    dx, dy = spots[j][0] - spots[i][0], spots[j][1] - spots[i][1]
                    if abs(dx) < 21.5 and abs(dy) < 8:
                        push = (8 - abs(dy)) / 2 + 0.05
                        sign = 1 if dy >= 0 else -1
                        spots[i][1] -= sign * push
                        spots[j][1] += sign * push
                        moved = True
            for spot in spots:
                spot[0] = min(max(spot[0], 11), A.COLS - 11)
                spot[1] = min(max(spot[1], 4.5), A.ROWS - 4.5)
            if not moved:
                break
        for p, spot in zip(group, spots):
            while len(p) < 8:
                p.append('')
            p.append([round(spot[0], 1), round(spot[1], 1)])


MOVED = {'dvalin-sky-arena': 'sites-hunt-7111', 'anemo-approach': 'mond-wp-8', 'anemo-field-basin': 'mond-wp-8'}
MOVED_OFFSET = {'dvalin-sky-arena': (45, -70), 'anemo-approach': (70, -40), 'anemo-field-basin': (150, -70)}


def fit(box_points, min_width, margin):
    xs, ys = zip(*box_points)
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w = max((x1 - x0) * (1 + margin), (y1 - y0) * (1 + margin) * A.ASPECT, min_width)
    h = w / A.ASPECT
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def kind(node):
    if node.get('hub'):
        return 'h'
    wp = node.get('waypoint')
    return ('s' if wp.get('kind') == 'statue' else 'w') if wp else ''


def roads(node_id):
    return [nodes[e['to']]['name'] for e in nodes[node_id].get('exits', []) if e['to'] in nodes]


def spread(points, gap=2.4, rounds=60):
    """Push pins apart (cell units) so that neighbouring dots stay separately hoverable."""
    pts = np.array(points, dtype=float)
    for _ in range(rounds):
        moved = False
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                d = pts[j] - pts[i]
                d[1] *= A.CELL_H / A.CELL_W
                dist = float(np.hypot(*d))
                if dist < gap:
                    if dist < 1e-6:
                        d = np.array([1.0, 0.3 * ((i + j) % 3 - 1)])
                        dist = float(np.hypot(*d))
                    push = (gap - dist) / 2 * d / dist
                    push[1] *= A.CELL_W / A.CELL_H
                    pts[i] -= push
                    pts[j] += push
                    moved = True
        if not moved:
            break
    pts[:, 0] = np.clip(pts[:, 0], 2, A.COLS - 3)
    pts[:, 1] = np.clip(pts[:, 1], 5, A.ROWS - 3)
    return pts.tolist()


all_link = {i: set() for i in nodes}
for i, n in nodes.items():
    for e in n.get('exits', []):
        if e['to'] in nodes:
            all_link[i].add(e['to'])
            all_link[e['to']].add(i)
enemy_of = {p[3]: p[6] for k, v in base.items() if int(k) >= 1 for p in v['pins'] if p[6]}


def nearby_enemies(node_id):
    """Enemies of the fields one or two exits away, for a warp point that has none of its own."""
    seen, ring, found = {node_id}, [node_id], []
    for _ in range(2):
        ring = [j for i in ring for j in sorted(all_link[i]) if j not in seen and not seen.add(j)]
        for j in ring:
            for name in enemy_of.get(j, []):
                if '近く：' + name not in found:
                    found.append('近く：' + name)
        if found:
            break
    return found[:6]


def enemies(pin, node_id):
    own = pin[6]
    if own or not kind(nodes[node_id]):
        return own
    return nearby_enemies(node_id) or own


def trunk_roads(members, where, link):
    """Roads between warp points only: direct exits, or a walk through up to three fields, thinned to a tree."""
    warp = [i for i in members if kind(nodes[i])]
    inside = set(members)
    edges = []
    for a in warp:
        seen, ring = {a}, [a]
        for hop in range(4):
            nxt = []
            for i in ring:
                for j in link[i]:
                    if j in inside and j not in seen:
                        seen.add(j)
                        if kind(nodes[j]):
                            if a < j:
                                d = np.hypot(where[a][0] - where[j][0], (where[a][1] - where[j][1]) * A.CELL_H / A.CELL_W)
                                edges.append((d * (1 + 0.25 * hop), a, j))
                        else:
                            nxt.append(j)
            ring = nxt
    root = {i: i for i in warp}

    def find(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i
    kept = []
    for d, a, b in sorted(edges):
        if find(a) != find(b):
            root[find(a)] = find(b)
            kept.append((a, b))
    return kept


# Official area names and frames (HoYoLAB interactive map, map_anchor/list, map 2, ja-jp).
ANCHORS = [a for a in json.load(open(sys.argv[4], encoding='utf-8'))['data']['list']]
# Chenyu Vale's three official frames share the one side map.
MERGE = {'沈玉の谷・南峰': '沈玉の谷', '沈玉の谷・上谷': '沈玉の谷', '来歆山': '沈玉の谷'}
SIDE_OF = {(1, 'ドラゴンスパイン'): 9, (1, '風止みの山'): 14, (2, '沈玉の谷'): 10, (6, 'オシカ・ナタ'): 15,
           (8, 'ノヴォキッチェヴ'): 17}
ANCHOR_ORDER = {MERGE.get(a['name'], a['name']): int(a['id']) for a in ANCHORS}
extra_side = {}


def official_area(x, y):
    inside = [(abs((a['r_x'] - a['l_x']) * (a['r_y'] - a['l_y'])), a['name']) for a in ANCHORS
              if a['l_x'] <= x <= a['r_x'] and a['l_y'] <= y <= a['r_y']]
    if not inside:
        inside = [(max(a['l_x'] - x, x - a['r_x'], 0) + max(a['l_y'] - y, y - a['r_y'], 0), a['name']) for a in ANCHORS]
    name = min(inside)[1]
    return MERGE.get(name, name)


geo = {k: v for k, v in base.items() if int(k) >= 9 and int(k) != 16}   # 16: the closed special area
checks = {}
world_points = {}
coords = {}      # node id -> official (x, y)
nation_boxes = {}
sub_boxes = {}
next_index = 25

for k in range(1, 9):
    title, area_names = NATIONS[k]
    old = base[str(k)]
    P, Q = [], []
    for p in old['pins']:
        a = catalog.get(nodes[p[3]].get('mapPoint'))
        if a and a['map_id'] == 2:
            P.append([p[0], p[1], 1])
            Q.append([a['x'], a['y']])
    M = np.linalg.lstsq(np.array(P), np.array(Q), rcond=None)[0]
    assert np.abs(np.array(P) @ M - np.array(Q)).max() < 3, k
    for p in old['pins']:
        coords[p[3]] = tuple(np.array([p[0], p[1], 1]) @ M)
    for node_id, anchor in MOVED.items():
        if node_id in coords and anchor in coords:
            dx, dy = MOVED_OFFSET[node_id]
            coords[node_id] = (coords[anchor][0] + dx, coords[anchor][1] + dy)

    # ---- area of every pin: the official area whose frame holds its map point ----
    area = {}
    for p in old['pins']:
        a = catalog.get(nodes[p[3]].get('mapPoint'))
        if a and a['map_id'] == 2:
            area[p[3]] = official_area(a['x'], a['y'])
    assert area, k
    ids = [p[3] for p in old['pins']]
    link = {i: set() for i in ids}
    for i in ids:
        for e in nodes[i].get('exits', []):
            if e['to'] in link:
                link[i].add(e['to'])
                link[e['to']].add(i)
    changed = True
    while changed:                      # along the roads first
        changed = False
        for i in ids:
            if i not in area:
                near = sorted((np.hypot(coords[i][0] - coords[j][0], coords[i][1] - coords[j][1]), area[j])
                              for j in link[i] if j in area)
                if near:
                    area[i] = near[0][1]
                    changed = True
    for i in ids:                       # then by distance
        if i not in area:
            area[i] = min((np.hypot(coords[i][0] - coords[j][0], coords[i][1] - coords[j][1]), a)
                          for j, a in area.items())[1]

    invented = set(area_names)

    def shown(i, name):
        head, _, rest = name.partition('・')
        return area[i] + '・' + rest if rest and head in invented else name
    for a in set(area.values()):
        if (k, a) in SIDE_OF:
            extra_side.setdefault(SIDE_OF[(k, a)], []).extend(p for p in old['pins'] if area[p[3]] == a)
    used = sorted({a for a in area.values() if (k, a) not in SIDE_OF}, key=lambda a: ANCHOR_ORDER[a])
    # ---- nation map ----
    box = fit([coords[i] for i in ids], 2600, 0.14)
    nation_boxes[k] = box

    def cell(point, b):
        return ((point[0] - b[0]) / (b[2] - b[0]) * A.COLS, (point[1] - b[1]) / (b[3] - b[1]) * A.ROWS)

    blue = A.VIOLET if k == 3 else A.ICE
    out, land, cls = A.paint(box, seed=f'nation{k}', detail=0.8, blue=blue)
    cells = spread([cell(coords[i], box) for i in ids], gap=1.6, rounds=20)
    for p, c in zip(old['pins'], cells):
        if nodes[p[3]].get('hub'):
            A.draw_house(out, c[1] - 1, c[0], big=True)
    rows, palette = A.encode(out)
    pins = [[round(c[0], 2), round(c[1], 2), shown(p[3], p[2]), p[3], roads(p[3]), p[5], p[6], kind(nodes[p[3]])]
            for p, c in zip(old['pins'], cells)]
    areas = []
    for a in used:
        members = [i for i in ids if area[i] == a]
        sub_box = fit([coords[i] for i in members], 1150, 0.30)
        sub_boxes[f'{k}-{a}'] = sub_box
        sub_out, sub_land, _ = A.paint(sub_box, seed=f'{k}{a}', blue=blue)
        sub_cells = spread([cell(coords[i], sub_box) for i in members])
        where = dict(zip(members, sub_cells))
        for i, j in trunk_roads(members, where, link):
            A.draw_road(sub_out, sub_land, where[i], where[j], dotted=True)
        for i in members:
            if nodes[i].get('hub'):
                A.draw_house(sub_out, where[i][1] - 1, where[i][0], big=True)
            elif kind(nodes[i]) == 's':
                A.draw_house(sub_out, where[i][1] - 1, where[i][0])
        sub_rows, sub_palette = A.encode(sub_out)
        by_id = {p[3]: p for p in old['pins']}
        # Warp points first (hub, statue, waypoint), each group from north to south.
        order = sorted(members, key=lambda i: ('hsw'.find(kind(nodes[i])) % 4 if kind(nodes[i]) else 9,
                                               where[i][1], where[i][0]))
        sub_pins = [[round(where[i][0], 2), round(where[i][1], 2), shown(i, by_id[i][2]), i, roads(i), by_id[i][5],
                     enemies(by_id[i], i), kind(nodes[i])] for i in order]
        tag_places(sub_pins)
        levels = [by_id[i][5] for i in members]
        centre = cell((np.mean([coords[i][0] for i in members]), np.mean([coords[i][1] for i in members])), box)
        geo[str(next_index)] = {'name': a, 'w': A.COLS, 'h': A.ROWS, 'rows': sub_rows, 'palette': sub_palette,
                                'pins': sub_pins, 'tier': 2, 'parent': k, 'lo': min(levels), 'hi': max(levels)}
        areas.append([a, next_index, round(centre[0], 1), round(centre[1], 1), min(levels), max(levels), ALIAS.get(a, a)])
        checks[f'{title} / {a}'] = {'index': next_index, 'rectangles': A.rect_count(sub_rows),
                                    'colors': len(sub_palette), 'pins': len(sub_pins),
                                    'warpPoints': sum(1 for p in sub_pins if p[7])}
        tags = [(p[8][0], p[8][1] + 5.5, f'{n + 1} ' + p[2].split('・')[-1][:5]) for n, p in enumerate(sub_pins[:7]) if p[7]]
        A.to_image(sub_rows, sub_palette, sub_pins, tags=tags).save(OUT / 'preview' / f'{next_index:02d}-{title}-{a}.png')
        next_index += 1
    for side, parent in SIDE_PARENT.items():
        if parent == k:
            lo, hi = LEVELS[side]
            areas.append([SIDE_NAMES[side], side, False, False, lo, hi, SIDE_NAMES[side]])
    # Keep the name tags apart (a tag is about 22 x 8 cells).
    tagged = [a for a in areas if a[2] is not False]
    for _ in range(40):
        for i, a in enumerate(tagged):
            for b in tagged[i + 1:]:
                if abs(a[2] - b[2]) < 23 and abs(a[3] - b[3]) < 9:
                    shift = (9 - abs(a[3] - b[3])) / 2 + 0.1
                    if a[3] <= b[3]:
                        a[3], b[3] = a[3] - shift, b[3] + shift
                    else:
                        a[3], b[3] = a[3] + shift, b[3] - shift
    for _ in range(200):               # keep them on the sheet without closing the gaps again
        moved = False
        for a in tagged:
            a[2] = min(max(a[2], 12), A.COLS - 12)
            a[3] = min(max(a[3], 9), A.ROWS - 3)
        for i, a in enumerate(tagged):
            for b in tagged[i + 1:]:
                if abs(a[2] - b[2]) < 23 and abs(a[3] - b[3]) < 9:
                    low, high = (a, b) if a[3] <= b[3] else (b, a)
                    gap = 9.1 - (high[3] - low[3])
                    if high[3] + gap <= A.ROWS - 3:
                        high[3] += gap
                    elif low[3] - gap >= 9:
                        low[3] -= gap
                    else:
                        (high if high[2] >= low[2] else low)[2] += 23.1 - abs(a[2] - b[2])
                    moved = True
        if not moved:
            break
    for a in tagged:
        a[2], a[3] = round(a[2], 1), round(a[3], 1)
    lo, hi = LEVELS[k]
    geo[str(k)] = {'name': old['name'], 'w': A.COLS, 'h': A.ROWS, 'rows': rows, 'palette': palette, 'pins': pins,
                   'tier': 1, 'parent': 0, 'lo': lo, 'hi': hi, 'areas': areas, 'gates': NEIGHBOURS[k]}
    checks[title] = {'index': k, 'rectangles': A.rect_count(rows), 'colors': len(palette), 'pins': len(pins),
                     'areas': [a[0] for a in areas]}
    A.to_image(rows, palette, pins, tags=[(a[2], a[3], a[0]) for a in tagged]).save(OUT / 'preview' / f'{k:02d}-{title}.png')
    world_points[k] = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)

for side, parent in SIDE_PARENT.items():
    entry = geo[str(side)]
    lo, hi = LEVELS[side]
    entry.update({'tier': 2, 'parent': parent, 'lo': lo, 'hi': hi})
    for p in entry['pins']:
        if len(p) < 8:
            p.append(kind(nodes[p[3]]))
        p[4] = roads(p[3])
    for p in entry['pins']:
        del p[8:]
        p[6] = enemies(p, p[3])
    have = {p[3] for p in entry['pins']}
    for p in extra_side.get(side, []):          # the nation's own points inside this official area
        if p[3] not in have:
            have.add(p[3])
            head, _, rest = p[2].partition('・')
            entry['pins'].append([p[0], p[1], SIDE_NAMES[side] + '・' + rest if rest else p[2], p[3], roads(p[3]), p[5],
                                  enemies(p, p[3]), kind(nodes[p[3]])])
    for p in entry['pins']:                      # working titles give way to the official name
        head, _, rest = p[2].partition('・')
        if rest and head in SIDE_HEAD.get(side, {}):
            p[2] = SIDE_HEAD[side][head] + '・' + rest
    known = {p[3]: (catalog[nodes[p[3]]['mapPoint']]['x'], catalog[nodes[p[3]]['mapPoint']]['y']) for p in entry['pins']
             if catalog.get(nodes[p[3]].get('mapPoint'), {}).get('map_id') == 2}
    if side in REDRAW and len(known) >= 3:
        # These lie on the Teyvat sheet: draw them from the official tiles like the other areas.
        members = [p[3] for p in entry['pins']]
        by_id = {p[3]: p for p in entry['pins']}
        spot = dict(known)
        centre = (np.mean([v[0] for v in known.values()]), np.mean([v[1] for v in known.values()]))
        for _ in range(6):                 # fields without a map point sit beside the place they open from
            for n, i in enumerate(members):
                if i not in spot:
                    near = [spot[j] for j in sorted(all_link[i]) if j in spot]
                    if near:
                        angle = 2.4 * (n + 1)
                        spot[i] = (near[0][0] + 38 * np.cos(angle), near[0][1] + 38 * np.sin(angle))
        for n, i in enumerate(members):
            spot.setdefault(i, (centre[0] + 60 * np.cos(2.4 * n), centre[1] + 60 * np.sin(2.4 * n)))
        side_box = fit(list(known.values()), REDRAW[side], 0.30)
        sub_boxes[f'side-{side}'] = side_box
        side_out, side_land, _ = A.paint(side_box, seed=f'side{side}')

        def side_cell(point):
            return ((point[0] - side_box[0]) / (side_box[2] - side_box[0]) * A.COLS,
                    (point[1] - side_box[1]) / (side_box[3] - side_box[1]) * A.ROWS)
        where = dict(zip(members, spread([side_cell(spot[i]) for i in members])))
        for i, j in trunk_roads(members, where, all_link):
            A.draw_road(side_out, side_land, where[i], where[j], dotted=True)
        for i in members:
            if nodes[i].get('hub'):
                A.draw_house(side_out, where[i][1] - 1, where[i][0], big=True)
            elif kind(nodes[i]) == 's':
                A.draw_house(side_out, where[i][1] - 1, where[i][0])
        entry['rows'], entry['palette'] = A.encode(side_out)
        order = sorted(members, key=lambda i: ('hsw'.find(kind(nodes[i])) % 4 if kind(nodes[i]) else 9, where[i][1], where[i][0]))
        entry['pins'] = [[round(where[i][0], 2), round(where[i][1], 2)] + by_id[i][2:8] for i in order]
        entry['w'], entry['h'] = A.COLS, A.ROWS
        entry['name'] = SIDE_NAMES[side]
        checks[f'side / {SIDE_NAMES[side]}'] = {'index': side, 'rectangles': A.rect_count(entry['rows']),
                                               'colors': len(entry['palette']), 'pins': len(entry['pins'])}
    tag_places(entry['pins'])
    if side in REDRAW and len(known) >= 3:
        A.to_image(entry['rows'], entry['palette'], entry['pins']).save(OUT / 'preview' / f'{side:02d}-{SIDE_NAMES[side]}.png')

# ---- world ----
box = fit([(b[0], b[1]) for b in nation_boxes.values()] + [(b[2], b[3]) for b in nation_boxes.values()], 20000, 0.04)
out, land, cls = A.paint(box, seed='world', detail=0.7, world=True)
areas = []
for k in range(1, 9):
    c = ((world_points[k][0] - box[0]) / (box[2] - box[0]) * A.COLS, (world_points[k][1] - box[1]) / (box[3] - box[1]) * A.ROWS)
    A.draw_house(out, c[1] + 2, c[0])
    lo, hi = LEVELS[k]
    areas.append([NATIONS[k][0], k, round(c[0], 1), round(min(max(c[1], 9), A.ROWS - 3), 1), lo, hi, NATIONS[k][0]])
rows, palette = A.encode(out)
geo['0'] = {'name': 'テイワット', 'w': A.COLS, 'h': A.ROWS, 'rows': rows, 'palette': palette, 'pins': [], 'tier': 0,
            'areas': areas}
checks['テイワット全体'] = {'index': 0, 'rectangles': A.rect_count(rows), 'colors': len(palette)}
A.to_image(rows, palette, tags=[(a[2], a[3], a[0]) for a in areas]).save(OUT / 'preview' / '00-テイワット.png')

worst = max(c['rectangles'] for c in checks.values())
assert worst <= 4508, worst
assert all(len(g['pins']) <= 199 for g in geo.values())
assert all(len(g['palette']) <= 60 for g in geo.values())
json.dump(geo, open(OUT / 'geo-tiers.json', 'w', encoding='utf-8'), ensure_ascii=False)
json.dump({'world': list(box), **{str(k): list(v) for k, v in {**nation_boxes, **sub_boxes}.items()}}, open(OUT / 'boxes.json', 'w'))
json.dump(checks, open(OUT / 'checks.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('entries', len(geo), 'worst rectangles', worst)
for name, c in checks.items():
    print(name, c)
