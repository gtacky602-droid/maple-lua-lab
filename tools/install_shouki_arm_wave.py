"""Patch MapleLogic010 with the WN02 limb gates and the Web attack contour."""
import argparse
from pathlib import Path


def install(source):
    web=(Path(__file__).resolve().parents[1]/'weekly-shouki.lua').read_text(encoding='utf8')
    rim=web[web.index(' local function armWaveRim'):web.index(' local function warnings(spec,c,w)')]
    edits=[
        ('local function az(spec,c)\nlocal bD={}',rim+'local function az(spec,c,w)\nlocal bD={}'),
        ("if c.t<bx[2] and(c.id~='WN13'or i==1 or c.t>=144)then",
         "local armAt=armWaveStart(w,c,i,bx[1])\nif c.t<bx[2] and armAt<bx[2] and(c.id~='WN13'or i==1 or c.t>=144)then"),
        ('b=b,start=bx[1],finish=bx[2],element=aj(c,i)','b=b,start=armAt,finish=bx[2],element=aj(c,i)'),
        ('ipairs(az(spec,w.cast))','ipairs(az(spec,w.cast,w))'),
        ('for _,aD in ipairs(az(spec,c))do\nlocal ak=aD.b','for _,aD in ipairs(az(spec,c,w))do\nlocal ak=aD.b'),
        ('local F=k[aD.element]\nG(ak.lo,ak.y-ak.h','local F=k[aD.element]\nif c.id==\'WN02\' then armWaveRim(ak,on,G) else\nG(ak.lo,ak.y-ak.h'),
        ('4,on and F or k.gold)\n   if not on and c.id==\'WN01\' then','4,on and F or k.gold)\nend\n   if not on and c.id==\'WN01\' then')]
    for old,new in edits:
        assert source.count(old)==1,old
        source=source.replace(old,new)
    return source


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('readback',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    src=a.readback/'MapleLogic010.lua';dst=a.output/src.name
    assert src.resolve()!=dst.resolve()
    dst.write_text(install(src.read_text(encoding='utf8')),encoding='utf8',newline='\n')
