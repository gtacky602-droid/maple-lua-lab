"""Extract ordered sprite and cue layers from a live Lua field encounter."""

import base64
import json
from collections import defaultdict
from functools import lru_cache
from math import isclose

from build_field_boss_openings import ROOT, read, sprite_files
from runtime import native
from test_coop_local import expand_rectangles

SCENE_DATA = ROOT / 'content/field-boss-scenes.json'
PROFILES = ('legacy', 'h48c32', 'h32c16')
PROJECTILES = {
    'wolflord-field-ruins': ('golden-skull', '黄金首'),
    'ruin-serpent-field-pit': ('drill-shell', '掘削弾'),
    'wenut-field-cavern': ('wind-orb', '風弾'),
    'yumka-field-ravine': ('yumka-flame-fruit', '炎の実'),
    'atocpan-overseer-ruin': ('overseer-water', '水の攻撃'),
    'spiritspeaker-field-grotto': ('spiritspeaker-echo', '影'),
    'immortal-construct-root-hollow': ('immortal-seed', '赤葉の種'),
    'drifting-snow-court': ('drifting-ice-sword', '氷剣'),
    'wavebinder-tide-cavern': ('wavebinder-thrown-anchor', '投げた錨'),
}
SHELL_ARENAS = {'anemo-field-basin': 'anemo', 'electro-field-shelf': 'electro'}
VIGIL_ARENA = 'windrest-vigil-court'
VIGIL_STAR = 'fallen-vigil-field-star-sprites-v1.json'


def verify_packed_draws(trip):
    """Compare the full ordered rectangle stream at a captured combat state."""
    state = trip.state
    packed = state.packRectArt
    counts = {}
    try:
        for profile in PROFILES[1:]:
            state.packRectArt = False
            plain = native(trip.core.frame(state, 'rect', profile))
            state.packRectArt = True
            packet = native(trip.core.frame(state, 'rect', profile))
            assert packet.get('rectBatches') and len(packet['draws']) < len(plain['draws'])
            assert list(expand_rectangles(packet)) == plain['draws'], (state.story.node, profile)
            counts[profile] = len(plain['draws'])
    finally:
        state.packRectArt = packed
    return counts


def draw_layer(trip, mode, profile, include_cocoons, cleared_quest=None):
    frame = trip.core.frame(trip.state, mode, profile)
    if cleared_quest:
        assert not frame.fieldBoss and frame.storyFirstClear.quest == cleared_quest
        return [], []
    assert frame.fieldBoss and frame.fieldBoss.drawCount
    count = frame.fieldBoss.overlayDrawCount or 0
    body = [native(frame.draws[i]) for i in range(1, frame.fieldBoss.drawCount - count + 1)]
    end = frame.commands - count
    overlay = [native(frame.draws[i]) for i in range(end + 1, frame.commands + 1)]
    if frame.storyDuel:
        # The story controller layers these floor markers after the field boss.
        last_body = frame.fieldBoss.drawCount - count
        cues = [(i, draw) for i, draw in frame.draws.items() if draw.duelCue]
        assert not cues or all(last_body < i <= end for i, _ in cues)
        overlay = [native(draw) for _, draw in cues] + overlay
    if include_cocoons and frame.radiantCocoons:
        effects = trip.lua.table(draws=trip.lua.table())
        trip.core.drawRadiantCocoons(trip.state,effects,trip.state.camera,True)
        marks = native(effects.draws)
        # The status marks are drawn after the player and before the boss's floor cues.
        assert marks == [native(frame.draws[i]) for i in range(end-len(marks)+1, end+1)]
        overlay = marks + overlay
    return body, overlay


@lru_cache(maxsize=64)
def pose_file(filename, preferred_directory=None):
    directories = (preferred_directory,) if preferred_directory else (
        'field-boss-packed/', 'motion-packed/', 'placement-packed/', '')
    for folder in directories:
        path = folder + filename
        if (ROOT / 'assets' / path).is_file():
            data = read('assets/' + path)
            return path, (data['source'], data['box'])
    raise FileNotFoundError(filename)


@lru_cache(maxsize=1)
def vigil_star_art():
    path, _ = pose_file(VIGIL_STAR)
    art = read('assets/' + path)
    grid = art['profiles']['h32c16']
    stride = 7 if grid.get('planarXY16') else 9 if grid.get('wide') else 5
    count = len(grid['runs']) if 'runs' in grid else len(base64.b64decode(grid['data'])) // stride
    return art, count


def describe_vigil_stars(trip, draws, camera):
    """Give the recorded stars sprite bounds while retaining the live gauge and text."""
    vigil = trip.core.frame(trip.state, 'sprite', 'legacy').fieldBoss.vigil
    if not vigil or not vigil.stars:
        return draws, ()
    stars = [(i, star) for i, star in vigil.stars.items() if star.layers > 0]
    art, count = vigil_star_art()
    gauges = 4
    start = len(draws) - len(stars) * (count + gauges)
    marked, subjects = list(draws[:start]), []
    assert len([draw for draw in marked if draw['kind'] == 'boss_sprite']) == 1
    height = art['profiles']['legacy']['height']
    width = height * art['box'][2] / art['box'][3]
    for i, star in stars:
        end = start + count
        marks = draws[end:end + gauges]
        assert [mark['kind'] for mark in marks] == ['rect', 'rect', 'rect', 'text']
        assert isclose(marks[-1]['x'], star.x - camera)
        marked.append(dict(kind='boss_sprite', x=star.x-camera, y=star.y, h=height,
                           w=width, flip=False, source=art['source'], box=art['box'],
                           anchorX=art['anchorX'], starTint=star.color))
        marked.extend(marks)
        subjects.append(dict(id=f'vigil-star-{i}', name=f'元素星 {i}'))
        start = end + gauges
    return marked, subjects


class FieldBattleScenes:
    def __init__(self, work, *, pose_directory=None):
        self.work = work
        self.pose_directory = pose_directory
        work.mkdir(exist_ok=True, parents=True)
        self.files = sprite_files()
        self.nodes = {n['id']: n for n in read('content/story-graph.json')['nodes']}
        self.openings = read('content/group-legend-openings.json') | read('content/field-boss-openings.json')
        self.views = defaultdict(dict)

    def parts(self, draws, node, camera, summon, trailing):
        indices = [i for i, draw in enumerate(draws) if draw['kind'] == 'boss_sprite']
        if not indices:
            assert all(draw['kind'] in ('rect', 'text', 'effect') for draw in draws), node
            return []
        subjects = self.openings[node]['parts']
        geo = node == 'geo-field-court'
        shell_asset = SHELL_ARENAS.get(node)
        if shell_asset:
            core_subject = subjects[-1]
            subjects = [dict(id=f"{core_subject['id']}-shell-{i}", name=f'外殻 {i}')
                        for i in range(1, len(indices))]
            subjects.append(core_subject)
        if summon:
            name = '金焔の羽根' if node == 'qucusaur-field-cavern' else '半人前'
            subjects = [*subjects, dict(id='boss-' + str(summon.id), name=name)]
        if node == 'config-device-field-workshop' and len(indices) == 2:
            subjects = [*subjects, dict(id='config-device-collector', name='集積器')]
        if node == 'maguu-field-dojo' and draws[indices[0]]['source'] == 'maguu-mask-source-v1.png':
            subjects = [dict(id='maguu-mask', name='押し出す仮面'), *subjects]
        subjects = [*subjects, *trailing]
        if node in PROJECTILES:
            key, label = PROJECTILES[node]
            count = len(indices) - len(subjects)
            shots = [dict(id=f'{key}-{i}', name=f'{label} {i}' if count>1 else label)
                     for i in range(1, count+1)]
            subjects = [*shots, *subjects]
        if not geo:
            assert len(indices) == len(subjects), (node, indices)
        floor = self.nodes[node]['platforms'][0]['y']
        parts = []
        shells = 0
        for j, i in enumerate(indices):
            draw = draws[i]
            candidates = self.files[draw['source'], tuple(draw['box'])]
            assert len(candidates) == 1, (node, candidates)
            filename, = candidates
            path, crop = pose_file(filename, self.pose_directory)
            assert crop == (draw['source'], draw['box'])
            if geo and filename == 'geo-shell-sprites.json':
                shells += 1
                subject = dict(id=f'geo-shell-{shells}', name=f'外殻 {shells}')
            elif geo and filename == 'geo-pillar-sprites.json':
                subject = dict(id='geo-pillar', name='岩の柱')
            elif geo:
                assert filename == 'geo-core-sprites.json'
                subject = next(part for part in subjects if part['name'] == '元素の核')
            else:
                subject = subjects[j]
                if subject['id'] == 'config-device-collector':
                    assert filename == 'config-device-field-collector-sprites-v1.json'
                if shell_asset:
                    layer = 'core' if j == len(indices) - 1 else 'shell'
                    assert filename == f'{shell_asset}-{layer}-sprites.json', (node, filename)
            if node == 'oceanid-field-reservoir' and j == 1:
                name = {'boar': '水猪', 'crane': '水鶴', 'frog': '水蛙'}[filename.split('-')[1]]
                subject = dict(subject, name='水の幻形・' + name)
            if node == 'atocpan-overseer-ruin' and subject['id'].startswith('overseer-water-'):
                kind = filename.removeprefix('overseer-field-').split('-sprites')[0]
                subject = dict(subject, name={'crest': '滑走水刃', 'plume': '噴流'}[kind])
            part = dict(id=subject['id'], name=subject['name'],
                        species='field-scene-' + filename.split('-sprites')[0],
                        file=path, box=draw['box'], x=draw['x'] + camera, y=floor,
                        hover=floor - draw['y'], h=draw['h'], flip=draw['flip'],
                        anchorX=draw['anchorX'])
            if 'opacity' in draw:
                part['opacity'] = draw['opacity']
            if 'starTint' in draw:
                part['starTint'] = draw['starTint']
            # Some recovery poses lower the body without narrowing the sprite.
            if not isclose(draw['w'], draw['h'] * draw['box'][2] / draw['box'][3]):
                part['w'] = draw['w']
            stop = indices[j + 1] if j + 1 < len(indices) else len(draws)
            layers = {'marks': draws[i + 1:stop]}
            if j == 0:
                layers['behind'] = draws[:i]
            for layer, commands in layers.items():
                marks = []
                for mark in commands:
                    assert mark['kind'] in ('rect', 'text', 'effect')
                    dx = mark['x'] - draw['x']
                    width = mark['w'] if mark['kind'] == 'rect' else 0
                    marks.append(dict(mark, x=-dx-width if draw['flip'] else dx,
                                      y=mark['y'] - draw['y']))
                if marks:
                    part[layer] = marks
            parts.append(part)
        return parts

    def capture(self, trip, key, label, move, tick, *, summon=None, trailing=(),
                include_cocoons=False, cleared_quest=None, camera=None):
        node = trip.state.story.node
        views = self.views[node]
        if key in views:
            return
        previous_camera, packed = trip.state.camera, trip.state.packRectArt
        if camera is None:
            camera = round(previous_camera)
        try:
            trip.state.camera, trip.state.packRectArt = camera, False
            body, overlay = draw_layer(trip, 'sprite', 'legacy', include_cocoons, cleared_quest)
            assert body or cleared_quest
            part_draws, subjects = describe_vigil_stars(trip, body, camera) if node == VIGIL_ARENA else (body, ())
            parts = self.parts(part_draws, node, camera, summon, [*trailing, *subjects])
            refs = {profile: sum(draw_layer(trip, 'rect', profile, include_cocoons, cleared_quest), []) for profile in PROFILES}
        finally:
            trip.state.camera, trip.state.packRectArt = previous_camera, packed
        (self.work / f'{node}-{key}.json').write_text(
            json.dumps(dict(png=body + overlay, **refs), ensure_ascii=False, separators=(',', ':')), 'utf8')
        view = dict(label=label, order=len(views), camera=camera, parts=parts, move=move, tick=tick)
        if cleared_quest:
            view['clearedQuest'] = cleared_quest
        captions = overlay if parts else body + overlay
        if captions:
            assert all(mark['kind'] in ('rect', 'text', 'effect') for mark in captions)
            view['captions'] = [dict(mark, x=mark['x'] + camera) for mark in captions]
        views[key] = view

    def write(self):
        data = read('content/field-boss-scenes.json')
        data.update(self.views)
        SCENE_DATA.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + '\n', 'utf8')
