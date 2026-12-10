"""Install the early WD03 landing forecast in R477 or its successors."""
import argparse
from pathlib import Path


def install(source):
    web=(Path(__file__).resolve().parents[1]/'weekly-dvalin.lua').read_text(encoding='utf8')
    anchor=' local function breathCue('
    present='     breathCue(foreground,c,t,headX+'
    assert source.count(anchor)==1 and source.count(present)==1 and 'local function breathForecast(' not in source
    forecast=web[web.index(' local function breathForecast('):web.index(anchor)]
    return source.replace(anchor,forecast+anchor).replace(present,'     breathForecast(foreground,c,t,s,spec.center,O)\n'+present)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('readback',type=Path);p.add_argument('output',type=Path)
    args=p.parse_args()
    out=args.output/'MapleLogic009.lua';src=args.readback/out.name
    assert out.resolve()!=src.resolve()
    args.output.mkdir(parents=True,exist_ok=True)
    out.write_text(install(src.read_text(encoding='utf8')),encoding='utf8',newline='\n')
