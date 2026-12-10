"""Replay response and input latency settings using the shipped WD03 controller."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experience import LEVELS
from tools.staged_weekly_test_support import staged_runtime


def scan(gil, output, cue, positions, overlay=None):
    ctx,lua=staged_runtime(gil,overlay,('MapleLogic009',) if overlay else ())
    boss=next(b for b in json.loads((ROOT/'content/weekly-boss-spawns.json').read_text(encoding='utf8'))['weeklyBosses'] if b['controller']=='dvalin')
    play=lua.execute((ROOT/'tools/audit_dvalin_reaction.lua').read_text(encoding='utf8'))(
        ctx.C,lua.table_from(boss['moves']['WD03'],recursive=True),boss['node'],boss['id'],
        LEVELS[19]['maple_reference_total_exp_to_reach'])
    rows=[]
    for x in positions:
        hp,low,first,end_x,zone,static_contact=play(x,324,1,'hold',0)
        cache={}
        for reaction in (15,20,24):
            for lag in (0,15,30):
                start=cue+reaction+lag
                if start not in cache:
                    success=None
                    failures=[]
                    overlap=None
                    if first==0:
                        success=['hold',0,0]
                    elif first>=start:
                        preferred=1 if x<435.6 else -1
                        for actionStart in sorted({start, max(start,55)}):
                            for kind,delay in [('walk',0),('dash',0),('jump',0),('both',0),
                                           ('jump',8),('jump',14),('both',8),('jump',22),('both',14),('jump',30),
                                           ('cross',72),('cross',82),('cross',60)]:
                                for direction in (preferred,-preferred):
                                    before,lowest,hit,_,_,contacts=play(x,actionStart,direction,kind,delay)
                                    if lowest==before:
                                        overlap=contacts
                                        success=[kind,direction,delay,actionStart]
                                        break
                                    failures.append(hit)
                                if success: break
                            if success: break
                    cache[start]={'route':success,'contactFramesOnSafeRoute':overlap,'earliestFailedRouteDamageTick':min(failures,default=None)}
                rows.append(dict(x=x,zone=zone,reactionFrames=reaction,latencyFrames=lag,
                                 inputTick=start,staticFirstLoss=first,staticRemaining=low,staticContactFrames=static_contact,**cache[start]))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(dict(stage=gil.stem,sha256=hashlib.sha256(gil.read_bytes()).hexdigest(),
                                      cue=cue,positions=positions,rows=rows),separators=(',',':'))+'\n',encoding='utf8')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('gil',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--cue',type=int,default=48)
    p.add_argument('--positions',type=float,nargs='+',required=True)
    p.add_argument('--overlay',type=Path)
    a=p.parse_args();scan(a.gil.resolve(),a.out,a.cue,a.positions,a.overlay)
