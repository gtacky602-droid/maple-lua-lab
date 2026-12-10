"""Sample final fitted foreground from a verified R474 readback, at 60 ticks/s."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

from PIL import Image, ImageDraw
from runtime import native
from test_raiden_giant_arm_motion import setup_cast
from test_shouki_compact_cast_budget import setup
from test_weekly_composed_tiles import instrument, pixels, setup_boss

STAGE_SHA = '16474fba8ab68c7b78847f4f0c3ef382347d63914d363effcb064660a3ec5abf'


def capture(gil, output):
    assert hashlib.sha256(gil.read_bytes()).hexdigest() == STAGE_SHA
    output.mkdir(parents=True, exist_ok=True)
    rows = {}
    groups = [['WA10', 'WD03'], ['WN01', 'WN01.cryo', 'WN02'], ['WR10', 'WR11', 'WR11.sweep', 'WR12', 'WR13', 'WR15']]
    with tempfile.TemporaryDirectory() as folder:
        view = gil.parent / 'work' / gil.stem / 'work/readback/MapleView.lua'
        shutil.copyfile(view, Path(folder) / view.name)
        ctx, lua, harness = instrument(gil, Path(folder))
        try:
            for group in groups:
                canvas = Image.new('RGB', (1280, len(group) * 204))
                label = ImageDraw.Draw(canvas)
                for line, move in enumerate(group):
                    if move in ('WA10', 'WD03'):
                        boss = 'andrius' if move == 'WA10' else 'dvalin'
                        state, weekly = setup_boss(ctx.C, lua, boss, move)
                        attr = 'tick'
                        ticks = [95, 108, 138, 168] if move == 'WA10' else [75, 90, 157, 233]
                    else:
                        attr = 't'
                        if move.startswith('WN'):
                            state, weekly, spec = setup(ctx, lua, move[:4])
                            if move == 'WN01.cryo':
                                weekly.cast = None
                                weekly.index = list(spec.orders[1].values()).index('WN01')+1
                                weekly.rest = 0
                                ctx.C.step(state, 1/60, lua.table())
                                assert weekly.cast.element == 'cryo'
                        else:
                            state, weekly, _, _, _ = setup_cast(lua, ctx.C, move)
                        windows = native(weekly.cast.move.windows)
                        if move == 'WR12':
                            ticks = [100, 120, 143, 405]
                        else:
                            first, last = windows[0]
                            ticks = [first-10, first, windows[-1][0] if len(windows)>1 else last-1, windows[-1][1]+8]
                    cast = weekly.cast
                    rows[move] = []
                    for column, tick in enumerate(ticks):
                        while cast[attr] < tick:
                            ctx.C.step(state, 1/60, lua.table())
                            assert weekly.cast is not None and weekly.cast[attr] == cast[attr]
                        frame = ctx.C.frame(state, 'sprite', 'h64c32')
                        runs, width = ctx.fitForeground(frame, 5504)
                        picture = pixels(runs, width)
                        canvas.paste(picture.resize((320, 180), Image.Resampling.NEAREST), (column*320, line*204+24))
                        label.text((column*320+5, line*204+5), f'{move}  t={tick}  {width}px  {len(runs)} rects')
                        rows[move].append(dict(tick=tick, width=width, rectangles=len(runs), hp=state.actors[1].hp,
                                          rgbSha256=hashlib.sha256(picture.tobytes()).hexdigest()))
                canvas.save(output / (group[0] + '.png'))
        finally:
            harness.cleanup()
    (output / 'samples.json').write_text(json.dumps(dict(stageSha256=STAGE_SHA, samples=rows), indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    capture(args.stage.resolve(), args.output)
