"""Apply only the trial geometry edits to the compact Primal Fire controller."""
from pathlib import Path
import argparse

ROOT=Path(__file__).resolve().parents[1]


def install(source):
    authored=(ROOT/'weekly-primal-fire.lua').read_text(encoding='utf8')
    start=source.index('modules["weekly-primal-fire"]=function()')
    end=source.index('modules["',start+38)
    section=source[start:end]
    def replace(before,after):
        nonlocal section
        if section.count(before)!=1:
            raise ValueError('Unexpected Primal Fire controller: '+before)
        section=section.replace(before,after)
    helpers=authored[authored.index(' local function footBounds('):authored.index(' local function project(')]
    # Other packed call sites refer to the existing, minified contact function.
    replace('local function an(a,z)\nreturn a.hp>0 and a.x>=z.lo and a.x<=z.hi and a.y>=z.y-z.h and a.y<=z.y+4\nend',helpers.replace('function inside(', 'function an(').rstrip())
    start_draw='local P=c.t>=z.at and 1 or .62\nF(z.lo,z.y-2'
    join='table.move(f.draws,1,#f.draws,#aV.draws+1,aV.draws);f.draws=aV.draws'
    replace(join,"local trialZones=c and (c.key=='WG14' or c.key=='WG15') and ar(w,spec,c)\nif trialZones then for _,z in ipairs(trialZones) do trialOutline(bu,z,c.t) end end\n"+join)
    replace('for _,z in ipairs(ar(w,spec,c))do\n'+start_draw,'for _,z in ipairs(trialZones or ar(w,spec,c))do\nif not trialZones then\n'+start_draw)
    last="if c.t>=z.at or c.key=='WG05'or c.key=='WG14'then F(z.lo,z.y-z.h,z.hi-z.lo,2,pale,P)end"
    replace(last,"if c.t>=z.at or c.key=='WG05'then F(z.lo,z.y-z.h,z.hi-z.lo,2,pale,P)end\nend")
    return source[:start]+section+source[end:]


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    with args.output.open('x',encoding='utf8',newline='\n') as dest:
        dest.write(install(args.input.read_text(encoding='utf8')))
