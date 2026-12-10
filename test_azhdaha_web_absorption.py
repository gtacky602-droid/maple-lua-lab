import argparse
import json
from pathlib import Path
from test_azhdaha_absorption_motion import arena
from test_coop_local import expand_rectangles
from runtime import runtime,native

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);a=p.parse_args()
    lua,C=runtime();s,w,spec=arena(C,lua,'hydro:cryo')
    w.primary.hp=990;C.step(s,1/60,lua.table());c=w.cast;rows=[]
    for t in (1,60,78,90,132,174,216,258,336,348,396,439):
        while c.t<t:C.step(s,1/60,lua.table())
        f=C.frame(s,'sprite','h32c16')
        parts=[d for d in f.draws.values() if d.source=='azhdaha-idle-source-v1.png']
        assert len(parts)>1 and max(d.y for d in parts)<=w.primary.y+.01
        floor=w.primary.y;records={}
        if t in (78,90,348):
            for profile in ('h48c32','h32c16'):
                s.packRectArt=False;raw=native(C.frame(s,'rect',profile).draws)
                s.packRectArt=True;fr=C.frame(s,'rect',profile)
                packet={'draws':native(fr.draws),'rectBatches':native(fr.rectBatches)}
                assert list(expand_rectangles(packet))==raw
                records[profile]={'raw':len(raw),'packed':len(packet['draws'])}
            s.packRectArt=False
        rows.append({'tick':t,'tiles':len(parts),'lastBodyPixel':max(d.y for d in parts),'floor':floor,
                    'hp':s.actors[1].hp,'form':w.form,'invulnerable':w.primary.invulnerable,'counts':records})
    a.out.write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
