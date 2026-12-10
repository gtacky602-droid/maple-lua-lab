"""Measure Signora's seal cues, HP contacts and non-damaging transitions at 60 Hz."""
import argparse
import hashlib
import json
import gzip
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_fill_holes

ROOT = Path(__file__).resolve().parents[1]


def intervals(ticks):
    ranges = []
    for t in ticks:
        if not ranges or t != ranges[-1][1]+1:
            ranges.append([t,t])
        else:
            ranges[-1][1] = t
    return ranges


def mask(rectangles):
    result = np.zeros((150,300), dtype=bool)
    for x,y,w,h in rectangles:
        left,right = max(0,round(x-330)),min(300,round(x+w-330))
        top,bottom = max(0,round(y-350)),min(150,round(y+h-350))
        if left<right and top<bottom:
            result[top:bottom,left:right] = True
    return result


def fields(rows):
    return [(row.tick, native(row.warning), native(row.active), row.hp, row.teleport,
             row.move, row.phase, row.bossInvulnerable) for row in rows.values()]


def check_controls(contact, side):
    hit_ticks = [t for t in range(311) if contact(side,t,0,480)]
    assert hit_ticks == list(range(300,306))
    xs = [x for x in range(-45,46) if contact(side,300,x,480)]
    ys = [y for y in range(370,491) if contact(side,300,0,y)]
    assert xs == list(range(-40,41)) and ys == list(range(382,487))
    # The actor's 9px half-width and the controller's 6px foot tolerance
    # are distinct from the world rectangle drawn on and above the floor.
    center = 383 if side<0 else 577
    edge = max(xs)-9
    floor,top = max(ys)-6, min(ys)-1
    corner = {}
    for t in hit_ticks:
        for dx,y,expected in [(-40,382,8),(40,486,8),(-40.01,480,0),
                               (40.01,480,0),(0,381,0),(0,381.01,8),(0,486.01,0)]:
            loss = contact(side,t,dx,y)
            assert loss == expected, (side,t,dx,y,loss)
            corner[f'{t}/{dx}/{y}'] = loss
    return [[center-edge,top,2*edge,floor-top]],hit_ticks,corner


def overlay(path, hit, warning, active):
    rgb=np.zeros((*hit.shape,3),dtype=np.uint8)
    rgb[:]=(26,30,41)
    rgb[hit]=(194,68,78)
    rgb[hit & binary_fill_holes(active)]=(54,131,116)
    rgb[warning]=(255,220,118)
    rgb[active]=(255,143,85)
    ys,xs=np.where(hit|warning|active)
    box = (max(0,int(xs.min())-15),max(0,int(ys.min())-10),
           min(300,int(xs.max())+16),min(150,int(ys.max())+11))
    im=Image.fromarray(rgb).crop(box)
    im.resize((im.width*3,im.height*3),Image.Resampling.NEAREST).save(path)


def measure(lua, core, controller, output):
    fns=lua.execute((ROOT/'tools/audit_signora_cocoon.lua').read_bytes())
    frames,contact,route,changing_side=fns(core,controller)
    output.mkdir(parents=True,exist_ok=True)
    result={'cases':{},'routes':[],'contacts':{},'source':'Controller draw commands and actual actor HP at 60 Hz'}
    for side,label in [(-1,'L'),(1,'R')]:
        shape,ticks,edges=check_controls(contact,side)
        result['contacts'][label]={'shape':shape,'active':intervals(ticks),'edgeHpLoss':edges}
        moving=[]
        for t,warning,active in native(changing_side(side)):
            rects=warning or active
            center=None
            if rects:
                center=(min(r[0] for r in rects)+max(r[0]+r[2] for r in rects))/2
                half=side if (t%360)<234 else -side
                assert center==(383 if half<0 else 577), (side,t,center)
            moving.append([t,center,'active' if active else 'warning' if warning else None])
        result['contacts'][label]['trackingAndSecondPulse']=moving
        for key in ['WS05.pyro','WS09','WS08']:
            rows,origin_hp=frames(key,side)
            data=fields(rows)
            hit_mask=mask(shape)
            missing,excess,any_missing,active_ticks,warnings=[],[],[],[],[]
            trace=[]
            for t,warning,active,hp,teleport,move,phase,invulnerable in data:
                hit=hit_mask if key=='WS08' and t in ticks else np.zeros_like(hit_mask)
                wm,am=mask(warning),mask(active)
                interior=binary_fill_holes(am) if am.any() else am
                unseen=int((hit & ~interior).sum())
                extra=int((interior & ~hit).sum())
                if wm.any(): warnings.append(t)
                if am.any(): active_ticks.append(t)
                if unseen: missing.append([t,unseen])
                if extra: excess.append([t,extra])
                if hit.any():
                    any_missing.append(int((hit & ~binary_fill_holes(am|wm)).sum()))
                    if t==ticks[0]:
                        overlay(output/f'{key}-{label}-f{t}.png',hit,wm,am)
                trace.append([t,warning,active,hp,teleport,move,phase,invulnerable,unseen,extra])
            entry={'frames':len(data),'firstTick':data[0][0],'lastTick':data[-1][0],
                   'warning':intervals(warnings),'activeDraw':intervals(active_ticks),
                   'missingActivePixels':missing,'outsideActivePixels':excess,
                   'maxMissingUsingEitherColor':max(any_missing,default=0),
                   'failedTicks': sorted({r[0] for r in missing+excess}),
                   'hpStart':origin_hp,'hpEnd':data[-1][3],
                   'destinationMarker':intervals([row[0] for row in data if row[4]])}
            if key=='WS08':
                assert warnings and entry['hpEnd']==origin_hp-8
                cue=warnings[0]
                entry['warningToFirstHitTicks']=ticks[0]-cue
                for offset in (-25,0,25):
                    for reaction,delay in [(-1,0),*((r,d) for r in (15,24) for d in (0,15,30))]:
                        trial=native(route(side,offset,reaction,delay,cue))
                        assert reaction>=0 or trial['hits'],trial
                        result['routes'].append(trial)
            else:
                assert origin_hp==data[-1][3] and not (active_ticks or missing or excess)
                if key=='WS05.pyro':
                    assert entry['destinationMarker']==[[0,101]]
                    assert data[0][5]=='WS05' and data[-1][5] is None
                else:
                    assert all(row[6]=='transform' and row[7] for row in data[:-1])
                    assert data[-1][6]=='pyro' and not data[-1][7]
            name=key+'-'+label
            result['cases'][name]=entry
            encoded=json.dumps(trace,ensure_ascii=False,separators=(',',':')).encode('utf8')
            (output/(name+'.json.gz')).write_bytes(gzip.compress(encoded,mtime=0))
            entry['traceSha256']=hashlib.sha256(encoded).hexdigest()
    (output/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print('cases',len(result['cases']),'routes',len(result['routes']),
          'unhurt',sum(not r['hits'] for r in result['routes'] if r['reaction']>=0))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('--packed',type=Path)
    p.add_argument('--overlay',type=Path)
    p.add_argument('--web-root',type=Path,help='Complete Web game checkout for a fixed-version comparison.')
    opts=p.parse_args()
    source=opts.web_root or ROOT
    sys.path.insert(0,str(source))
    from runtime import native, runtime
    if opts.packed:
        from audit_packed_roar import load_engine
        lua,ctx=load_engine(opts.packed,opts.overlay or opts.packed)
        core=ctx.C
        controller=ctx.modules['weekly-signora']()(core)
    else:
        lua,core=runtime()
        controller=lua.execute((source/'weekly-signora.lua').read_bytes())(core)
    measure(lua,core,controller,opts.out)
