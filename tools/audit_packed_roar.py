"""Load the packed boot queue to the core-ready boundary, then compare WA10 HP per tick."""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import re
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from runtime import LuaRuntime


def load_engine(base, changed):
    lua = LuaRuntime(unpack_returned_tuples=True)
    ctx = lua.table(modules=lua.table(), refs=lua.table())
    boot = (base / 'MapleBoot.lua').read_text(encoding='utf8')
    queue = re.findall(r'"(Maple\w+)"', boot.splitlines()[0])
    assert queue[-1] == 'MapleView'
    for module in queue[:-1]:
        alternate = changed / (module + '.lua')
        file = alternate if alternate.is_file() else base / (module + '.lua')
        lua.execute(file.read_bytes())(ctx)
    return lua, ctx


def check(lua, ctx):
    sample = lua.eval("""function(ctx, spec, spot, height)
       local C=ctx.C
       local wolf=ctx.modules['weekly-andrius']()(C)
       local s=C.new(12)
       local a=s.actors[1]
       a.x,a.y,a.hp,a.inv,a.vy,a.ground=spot,height,140,0,0,true
       s.actors[2].hp=0
       local w={primary={id=spec.entity,hp=spec.hp,maxhp=spec.hp,dir=-1,x=spec.center,y=480,
                level=spec.level},phase='combat'}
       wolf.spawn(s,w,spec)
       w.stage='P2';w.awakened=true;w.transitioned=true;w.index=1
       spec.rotation={'WA10'}
       local hp,hits={},{}
       for t=1,spec.moves.WA10.total do
        s.t=t/60
        a.inv=math.max(0,a.inv-1/60)
        wolf.prepare(s,w,spec,nil,1/60)
        local before=a.hp
        wolf.finish(s,w,spec)
        hp[t]=a.hp
        if before~=a.hp then hits[#hits+1]={t,before,a.hp} end
       end
       return hp,hits
    end""")
    spec = next(row for _, row in ctx.refs[547].items() if row.controller == 'andrius')
    assert spec.moves.WA10.id == 'WA10'
    output = []
    for name, x, y in [('inside',480,480), ('left-edge-overlap',235,480), ('right-edge-overlap',725,480),
                       ('outside',810,480), ('upper-platform',480,356.8)]:
        hp, hits = sample(ctx, spec, x, y)
        trace = list(hp.values())
        output.append(dict(case=name, x=x, feet=y, frames=len(trace), ticks=[
            list(row.values()) for row in hits.values()], hp_trace_sha256=hashlib.sha256(bytes(trace)).hexdigest()))
    assert output[0]['ticks'] and not output[-1]['ticks'] and not output[-2]['ticks']
    return output


if __name__ == '__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('readback',type=Path)
    p.add_argument('module_dir',type=Path)
    p.add_argument('report',type=Path)
    args=p.parse_args()
    before=check(*load_engine(args.readback,args.module_dir/'before'))
    after=check(*load_engine(args.readback,args.module_dir/'after'))
    assert before == after
    args.report.write_text(json.dumps({'before':before,'after':after},indent=2)+'\n',encoding='utf8')
    print(before)
