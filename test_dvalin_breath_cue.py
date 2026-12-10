"""Compare both sweep directions, all ticks, and a reaction after the first marker."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

from PIL import Image, ImageDraw
from test_weekly_composed_tiles import instrument, pixels, setup_boss
from tools.install_dvalin_breath_cue import patch
from runtime import runtime

ACTIVE = {'#49ff89', '#cdffe2'}
WARNING = '#a6ffb1'


def run(C, lua, ctx, actor_x, dodge, budget, candidate):
    state, weekly = setup_boss(C, lua, 'dvalin', 'WD03')
    actor = state.actors[1]
    actor.x = actor_x
    trace, warning, activation, maximum, minimum = [], None, None, 0, 640
    span_error = 0
    covered_frames = 0
    # The compositor returns picture runs in 960x540 logical coordinates.
    read_extent = lua.eval("""function(runs)
      local l,r,t,b=10000,-10000,10000,-10000
      for _,p in ipairs(runs) do
       if p[5]=='#49ff89' or p[5]=='#cdffe2' then
        l=math.min(l,p[1]); r=math.max(r,p[1]+p[3])
        t=math.min(t,p[2]); b=math.max(b,p[2]+p[4])
       end
      end
      return l,r,t,b
    end""")
    images = []
    for tick in range(1, 324):
        # Stand through the lock and a 24-frame reaction, then leave the locked platform.
        direction = 'left' if actor_x < 480 else 'right'
        controls = {direction: True} if dodge and 72 <= tick < 143 else {}
        if dodge and tick == 86:
            C.action(state, 'jump')
        if dodge and 86 <= tick < 94:
            controls['jump'] = True
        C.step(state, 1/60, lua.table_from(controls))
        cast = weekly.cast
        assert cast.tick == tick
        trace.append([actor.hp, actor.x, actor.y, weekly.primary.hp, cast.beamX])
        frame = C.frame(state, 'sprite', 'h64c32')
        marker = []
        for index in range(1, len(frame.draws)+1):
            d = frame.draws[index]
            if d.kind == 'rect' and (d.color in ACTIVE or d.color == WARNING):
                marker.append(d)
        if candidate:
            assert bool(marker) == (cast.left is not None and tick < 234)
            if marker and tick < 90:
                warning = warning or tick
                assert all(d.color == WARNING for d in marker)
            elif marker:
                activation = activation or tick
                x = cast.beamX
                assert all(d.color in ACTIVE and d.x >= x-38 and d.x+d.w <= x+38
                           and d.y >= 390 and d.y+d.h <= 480 for d in marker)
                assert min(d.x for d in marker)==x-38 and max(d.x+d.w for d in marker)==x+38
                assert min(d.y for d in marker)==390 and max(d.y+d.h for d in marker)==480
        if budget:
            rects, width = ctx.fitForeground(frame, 5504)
            maximum, minimum = max(maximum, len(rects)), min(minimum, width)
            if candidate and 90 <= tick < 234:
                actual = read_extent(rects)
                expected = [cast.beamX-38, cast.beamX+38, 390, 480]
                err = max(abs(a-b)*width/960 for a,b in zip(actual,expected))
                assert err <= 2, (actor_x, tick, actual, expected, err)
                covered_frames += 1
                span_error = max(span_error,err)
            if tick in (75, 90, 157, 233):
                images.append(pixels(rects, width))
    if dodge:
        assert actor.hp == trace[0][0]
    return trace, {'visibleActiveFrames':covered_frames,'finalExtentErrorAt640Px':round(span_error,4) if covered_frames else None,'firstCue':warning,'firstActive':activation,'minimumWidth':minimum if budget else None,
                   'maximumRects':maximum if budget else None,'initialHP':trace[0][0],'finalHP':trace[-1][0]}, images


def check(gil, output, installed=None):
    readback = gil.parent/'work'/gil.stem/'work/readback'
    output.mkdir(parents=True, exist_ok=True)
    board = Image.new('RGB',(1280, 408))
    label = ImageDraw.Draw(board)
    zoom = Image.new('RGB', (1280, 360))
    scans = {}
    reference = {}
    for candidate in [False, True]:
        with tempfile.TemporaryDirectory() as folder:
            overlay = Path(folder)
            shutil.copyfile(readback/'MapleView.lua', overlay/'MapleView.lua')
            if candidate and not installed:
                module = readback/'MapleLogic009.lua'
                (overlay/module.name).write_text(patch(module.read_text(encoding='utf8')), encoding='utf8')
            ctx, lua, harness = instrument(installed if candidate and installed else gil, overlay)
            try:
                for actor_x in (436, 524):
                    for dodge in (False, True):
                        key = f'{actor_x}-'+('walk' if dodge else 'stand')
                        trace, stats, images = run(ctx.C, lua, ctx, actor_x, dodge, not dodge, candidate)
                        if candidate:
                            assert trace == reference[key], key
                        else:
                            reference[key] = trace
                        scans[('after-' if candidate else 'before-')+key] = stats
                        if actor_x==436 and not dodge:
                            for i, im in enumerate(images):
                                offset = int(candidate)*204
                                board.paste(im.resize((320,180),Image.Resampling.NEAREST), (320*i,offset+24))
                                # Keep the entire 76x90 target at native resolution.
                                zoom.paste(im.crop((160,180,480,360)), (320*i, int(candidate)*180))
                                label.text((320*i+4,offset+5), f'{"after" if candidate else "before"}  t={(75,90,157,233)[i]}')
            finally:
                harness.cleanup()
    lua,C = runtime()
    for x in (436,524):
        trace, stats, _ = run(C,lua,None,x,False,False,True)
        scans[f'web-{x}'] = stats
    zoom.save(output/'crop.png')
    board.save(output/'compare.png')
    data=dict(stage=gil.stem,stageSha256=hashlib.sha256(gil.read_bytes()).hexdigest(),ticksPerCase=323,
              installedSha256=hashlib.sha256(installed.read_bytes()).hexdigest() if installed else None,
              gameplayTraceMatches=True,activeOverhangPx=0,activeMissingExtentPx=0,cases=scans)
    (output/'results.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('gil',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--installed',type=Path,help='Compare an exported GIL to the parent, using its shipped logic')
    a=p.parse_args()
    check(a.gil.resolve(),a.output,a.installed and a.installed.resolve())
