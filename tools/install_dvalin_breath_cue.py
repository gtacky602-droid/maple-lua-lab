"""Apply the Web breath cue to a copy of a native MapleLogic009 readback."""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEAD = "    C.drawDvalinWeeklyArt(layer,headX,headY,'head',115,mode,profile,flip)"
NATIVE_ANCHOR = "if c then\n   stormMotion(foreground,c,w,spec,ae,af)"


def patch(source):
    web = (ROOT/'weekly-dvalin.lua').read_text(encoding='utf-8')
    start = web.index(' local function breathCue(')
    stop = web.index(' local function rect(', start)
    cue = web[start:stop]
    call = web[web.index(HEAD)+len(HEAD):].split('\n   end', 1)[0]
    call='\n'.join(line for line in call.split('\n') if 'breathForecast(' not in line)
    assert "breathCue(foreground,c,t," in call and call.endswith('    end')
    assert source.count(HEAD) == source.count(NATIVE_ANCHOR) == 1
    assert 'local function breathCue(' not in source
    return source.replace(NATIVE_ANCHOR, cue+NATIVE_ANCHOR).replace(HEAD, HEAD+call.replace(',rect)', ',O)'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('readback', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    src = args.readback/'MapleLogic009.lua'
    dst = args.output/src.name
    assert src.resolve() != dst.resolve()
    dst.write_text(patch(src.read_text(encoding='utf-8')), encoding='utf-8', newline='\n')
