"""Install Shouki's live contact indicators in MapleLogic010."""
import argparse
from pathlib import Path

def install(source):
    web=(Path(__file__).resolve().parents[1]/'weekly-shouki.lua').read_text(encoding='utf8')
    start=' local function armWaveRim('
    rims=web[web.index(' local function threatRim('):web.index(start)]
    edits=[
        (start,rims+start),
        ("if remaining>0 and remaining<=24 then\n     local phase=(24-remaining)/24\n     for tier=0,2 do", "if remaining>0 and remaining<=60 then\n     local phase=(60-remaining)/60\n     for tier=0,2 do"),
        ("o.core={x=x,y=cy,exposed=aI}","o.core={x=x,y=cy,exposed=aI}\nif aI then coreTargetRim(x,cy,G) end"),
        ("for _,p in ipairs(w.floors)do\nG(p.x-p.width/2,y-7","for _,p in ipairs(w.floors)do\nG(p.x-p.width/2,y-5,p.width,10,p.element=='pyro' and '#ff9966' or '#99eaff')\nG(p.x-p.width/2,y-7"),
        ('local on=aD.start<=c.t\nlocal F=k[aD.element]',"local on=aD.start<=c.t\nif on and c.id=='WN12' then ak=as(e.x+c.dir*35,57,y,106) end\nlocal F=k[aD.element]"),
        ('b.warnings[#b.warnings+1]={lo=ak.lo',"if on and c.id~='WN02' then threatRim(ak,G) end\nb.warnings[#b.warnings+1]={lo=ak.lo"),
        ("for _,p in ipairs(c.shots)do\n   if c.id=='WN03' then","for _,p in ipairs(c.shots)do\n   boltRim(p,G)\n   if c.id=='WN03' then"),
        ("  if name=='failure' then\n   local tick=w.stageTick","  if name=='failure' then\n   if w.stageTick==spec.moves.WN16.windows[1][1] then threatRim({lo=0,hi=960,y=y,h=480},G) end\n   local tick=w.stageTick")
    ]
    for old,new in edits:
        assert source.count(old)==1,old
        source=source.replace(old,new)
    return source

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('readback',type=Path);parser.add_argument('output',type=Path)
    args=parser.parse_args()
    target=args.output/'MapleLogic010.lua';src=args.readback/target.name
    assert target.resolve()!=src.resolve()
    args.output.mkdir(parents=True,exist_ok=True)
    target.write_text(install(src.read_text(encoding='utf8')),encoding='utf8',newline='\n')
