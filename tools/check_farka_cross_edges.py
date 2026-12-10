"""Sample actor-centre limits for FK04's diagonals in the extracted native geometry module."""
import argparse,json,math
from pathlib import Path
from check_farka_cross import OUT,ROOT,SHAPES
from runtime import runtime
def main(gils):
    vm,_=runtime()
    funcs=[vm.execute((ROOT/'stygian-geometry.lua').read_text('utf8'))]
    for gil in gils:
        p=gil.parent/'work'/gil.stem/'work/readback/MapleLogic012.lua'
        s=p.read_text('utf8');marker='modules["stygian-geometry"]=function()'
        assert s.count(marker)==1
        module=s.split(marker)[1].split('\nmodules["',1)[0].strip()
        assert module.endswith('end')
        funcs.append(vm.execute(module[:-3]))
    arena=vm.table(arena=vm.table(left=40,right=920,floor=480,unit=88))
    rows=[]
    for side in (-1,1):
        for origin in (75,480,885):
            ox=min(888,max(72,origin+side*.2*88))
            for index,(u0,v0,u1,v1,r) in enumerate(SHAPES,1):
                spec=vm.table(kind='capsule',u0=u0,v0=v0,u1=u1,v1=v1,radius=r)
                geoms=[f.shape(arena,spec,ox,side,480) for f in funcs]
                x0,y0=ox+side*u0*88,480-v0*88;x1,y1=ox+side*u1*88,480-v1*88
                def predicts(x,y):
                    for vx in (x-8,x,x+8):
                        if not 40<=vx<=920:continue
                        for vy in (y-8,y-32,y-58):
                            dx,dy=x1-x0,y1-y0
                            q=min(1,max(0,((vx-x0)*dx+(vy-y0)*dy)/(dx*dx+dy*dy)))
                            if (vx-x0-q*dx)**2+(vy-y0-q*dy)**2<=(r*88)**2:return True
                    return False
                for foot in (360,400,440,480):
                    points=[x for x in range(20,941) if predicts(x,foot)]
                    if not points:continue
                    for x,sign in ((min(points),-1),(max(points),1)):
                        lo,hi=0,3
                        for _ in range(25):
                            m=(lo+hi)/2
                            if predicts(x+sign*m,foot):lo=m
                            else:hi=m
                        for e in (-.01,.01):
                            px=x+sign*((lo+hi)/2+e);body=vm.table(x=px,y=foot,hp=140)
                            checks=[f.bodyContact(g,body) for f,g in zip(funcs,geoms)]
                            assert checks==[predicts(px,foot)]*3,(origin,index,px,foot,checks)
                            rows.append([origin,side,index,foot,px,e,checks[0]])
    (OUT/'contact-edges.json').write_text(json.dumps(dict(count=len(rows),samples=rows),separators=(',',':'))+'\n','utf8')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('gils',nargs=2,type=Path);main(p.parse_args().gils)
