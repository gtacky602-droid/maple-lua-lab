"""Load palette-indexed pose grids into the local Lua simulator."""
import base64
import json
from functools import lru_cache, partial
from itertools import groupby
import zlib


def record_reader(encoded):
    return partial(base64.b64decode, encoded, validate=True)


def read_packed_pose(path, *, defer=False):
    pose = json.loads(path.read_bytes())
    for grid in pose['profiles'].values():
        read = record_reader(grid['data'])
        grid['data'] = read if defer else read()
    return pose


@lru_cache(maxsize=10)
def _shared_pack(path, modified_ns, size):
    # Each session owns its Lua tables. The unchanged source strings can be shared.
    return json.loads(path.read_bytes())


def shared_pack(path):
    stat = path.stat()
    return _shared_pack(path, stat.st_mtime_ns, stat.st_size)


def deferred_grid(lua, prepare, grid):
    metadata = {key: value for key, value in grid.items() if key != 'data'}
    read_records = record_reader(grid['data'])
    return prepare(lua.table_from(metadata, recursive=True), read_records)


def load_pose_pack(lua, root, filename):
    poses = shared_pack(root / 'assets' / filename)
    prepare = lua.execute((root / 'packed-poses.lua').read_text(encoding='utf8'))
    result = {}
    for name, pose in poses.items():
        metadata = {key: value for key, value in pose.items() if key != 'profiles'}
        art = lua.table_from(metadata, recursive=True)
        art.profiles = lua.table()
        for key, grid in pose['profiles'].items():
            art.profiles[key] = deferred_grid(lua, prepare, grid)
        result[name] = art
    return result


@lru_cache(maxsize=24)
def bitmap_grid(profile_width, profile_height, color_count, encoded):
    """Turn the shared indexed bitmap into vertically merged equal-color runs."""
    data = zlib.decompress(base64.b64decode(encoded, validate=True), wbits=-15)
    palette_end = color_count * 3
    colors = [None] + ['#' + data[i:i + 3].hex() for i in range(0, palette_end, 3)]
    pixels = data[palette_end:]
    assert len(pixels) == profile_width * profile_height
    runs, previous = [], {}
    for y in range(profile_height):
        current, x = {}, 0
        row = pixels[y * profile_width:(y + 1) * profile_width]
        for color, group in groupby(row):
            width = len(list(group))
            if color:
                key = (x, width, color)
                rect = previous.get(key)
                if rect is None:
                    rect = [x, y, width, 1, colors[color]]
                    runs.append(rect)
                else:
                    rect[3] += 1
                current[key] = rect
            x += width
        previous = current
    return dict(width=profile_width, height=profile_height, runs=runs)


def load_bitmap_poses(lua, path):
    art = {}
    for name, pose in shared_pack(path)['poses'].items():
        profiles = {key: bitmap_grid(row['width'], row['height'], row['colors'], row['data'])
                    for key, row in pose['profile'].items()}
        art[name] = dict(anchorX=pose['anchorX'], box=pose['box'], profiles=profiles)
    return lua.table_from(art, recursive=True)
