import json, sys
from pathlib import Path
from unittest.mock import patch
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE.parent / 'maple-native-r563-companion-defense'))
from roundtrip_check_lib import session
root, stage = Path(sys.argv[1]), sys.argv[2]
with patch.object(Path, 'mkdir', return_value=None):
    ctx, lua, codec, text, H, said = session(stage, root=root)
H.newStory()
def update(n=2):
    for _ in range(n): ctx.update(.1)
update()
C = ctx.C
s = ctx.state()[0]
child = lambda obj, k: obj.GetChild(obj, k)
lua.execute("function __node(C,s,node,level) s.progression.level=level;C.enterStoryNode(s,node) end")
lua.globals().__node(C, s, 'mond-town', 1)
lua.eval("function(s) s.story.visited['mond-wp-8']=true;s.story.visited['mond-wp-12']=true end")(s)
update()
a = ctx.hud.Atlas
child(ctx.hud.Mini, 'Map').click(); update()
ui = json.load(open(HERE / 'work/base/ui.json', encoding='utf-8'))
def find(n, name):
    if n.get('name') == name: return n
    for c in n.get('children', []):
        r = find(c, name)
        if r: return r
tree = find(ui['clientInterfaces'][0]['root'], 'Atlas')

scalars = lua.eval("""function(t) local o={} for k,v in pairs(t) do local y=type(v)
 if y=='number' or y=='boolean' then o[k]=v elseif y=='string' then
  if (k=='imageColor' or k=='color') and #v==4 then o[k]=string.format('#%02x%02x%02x',v:byte(1),v:byte(2),v:byte(3)) else o[k]=v end end end return o end""")
r2 = lambda v: round(v, 2) if isinstance(v, float) else v
def props(o):
    return {k: r2(v) for k, v in scalars(o).items()}
plain = [c for c in tree['children'] if not c['name'].startswith(('Tile', 'Pin', 'Floor'))]
def controls():
    out = {}
    for c in plain:
        o = child(a, c['name'])
        p = props(o)
        for k in c.get('children', []):
            q = props(child(o, k['name']))
            if q: p[k['name']] = q
        out[c['name']] = p
    return out
def pins():
    out = []
    for i in range(1, 200):
        o = child(a, 'Pin' + str(i))
        if o.visible:
            out.append([r2(o.x), r2(o.y), props(child(o, 'Core')).get('imageColor', ''), props(child(o, 'Dot')).get('imageColor', '')])
    return out
def tiles():
    pal, out = [], []
    for i in range(1, 4509):
        o = child(a, 'Tile' + str(i))
        if o.visible:
            col = props(o)['imageColor']
            if col not in pal: pal.append(col)
            out += [round(o.x - o.w / 2 + 580, 1), round(252 - o.y - o.h / 2, 1), round(o.w, 1), round(o.h, 1), pal.index(col)]
    return {'palette': pal, 'rects': out}
def rowlinks(region):
    out = []
    for i in range(1, 9):
        item = ctx.hud.rows[i]
        if not item: out.append(None)
        elif item.more: out.append('more')
        elif item.geo is not None: out.append(f'{item.geo}')
        else: out.append('pin')
    return out
click = lambda *names: [(child(a, n).click(), update()) for n in names]
maps, states = {}, {}
def visit(region, enter):
    """enter() brings the atlas to `region` page 0 with nothing picked."""
    enter()
    assert ctx.hud.region == region, (region, ctx.hud.region)
    g = ctx.geo[region]
    entry = {'name': g.name, 'tier': g.tier or 0, 'parent': g.parent, 'tiles': tiles(), 'pages': 0}
    if region:
        click('East'); entry['east'] = ctx.hud.region; click('West'); assert ctx.hud.region == region
        click('West'); entry['west'] = ctx.hud.region; click('East'); assert ctx.hud.region == region
        entry['gates'] = []
        for i in range(1, 4):
            if child(a, 'Gate' + str(i)).visible:
                click('Gate' + str(i)); entry['gates'].append(ctx.hud.region); enter()
    page, children = 0, []
    while True:
        enter()
        for _ in range(page): click('Realm8')
        links = rowlinks(region)
        base = controls()
        st = {'controls': base, 'pins': pins(), 'rows': links, 'picks': {}}
        for i, kind in enumerate(links, 1):
            if kind == 'pin':
                click('Realm' + str(i))
                now, pn = controls(), pins()
                st['picks'][i] = {'controls': {k: v for k, v in now.items() if v != base[k]},
                                  'pins': [[j] + p for j, p in enumerate(pn) if p != st['pins'][j]]}
            elif kind not in (None, 'more') and kind not in children:
                children.append(kind)
        states[f'{region}:{page}'] = st
        page += 1
        if 'more' not in links: break
        enter()
        for _ in range(page): click('Realm8')
        if (ctx.hud.listPage or 0) != page or rowlinks(region) == states[f'{region}:0']['rows'] and controls() == states[f'{region}:0']['controls']:
            break
    entry['pages'] = page
    maps[str(region)] = entry
    return [int(c) for c in children]
def to_world():
    while ctx.hud.region != 0: click('Home')
    while (ctx.hud.listPage or 0) != 0 or ctx.hud.picked: click('Home') if ctx.hud.region else None; break
nations = visit(0, to_world)
order = ['0']
for k in nations:
    slot = nations.index(k) + 1
    def enter_nation(slot=slot):
        to_world(); click('Realm' + str(slot))
    kids = visit(k, enter_nation)
    order.append(str(k))
    per_rows = states[f'{k}:0']['rows']
    for kid in kids:
        def enter_area(kid=kid, k=k):
            enter_nation()
            for _ in range(20):
                rows_now = rowlinks(k)
                if str(kid) in rows_now:
                    click('Realm' + str(rows_now.index(str(kid)) + 1)); return
                click('Realm8')
            raise AssertionError(kid)
        visit(kid, enter_area)
        order.append(str(kid))
    print(k, maps[str(k)]['name'], len(kids), flush=True)
out = {'stage': stage, 'order': order, 'maps': maps, 'states': states, 'atlas': props(a)}
Path(sys.argv[3]).write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
print(len(maps), 'maps', len(states), 'states', sum(len(s['picks']) for s in states.values()), 'picks')
