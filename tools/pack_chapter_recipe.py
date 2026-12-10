"""Encode the indexed raster, paint order and canonical-run repair references."""
import argparse, base64, gzip, json, zlib
from pathlib import Path
from audit_boss_raster import runs

def source(path):
    return json.loads(gzip.decompress(path.read_bytes()))

def encode(entry,layer,repair_count,zopfli,guide):
    grid=entry['profile']['h48c32']
    raw=zlib.decompress(base64.b64decode(grid['data']),-15)
    colors=grid['colors']
    pal=[raw[i:i+3] for i in range(0,3*colors,3)]
    explicit=zlib.decompress(base64.b64decode(layer['data']),-15)
    tuples=[explicit[i:i+7] for i in range(0,len(explicit),7)]
    first=list(dict.fromkeys(pal.index(q[4:])+1 for q in tuples[:-repair_count]))
    assert len(first)==colors
    refs={bytes([x,y,w-1,h-1])+bytes.fromhex(c[1:]):i+1 for i,(x,y,w,h,c) in enumerate(runs(grid))}
    ids=[refs[r] for r in tuples[-repair_count:]]
    assert sorted(ids)==ids
    packed=bytearray(raw+bytes(first))
    last=0
    for idx in ids:
        delta=idx-last
        while delta>=255:
            packed.append(255)
            delta-=255
        packed.append(delta)
        last=idx
    if guide:
        # Each source span belongs to the earliest overpaint rectangle containing it.
        # A zero opens the next ordered rectangle; positive values refer back.
        instructions=[]
        seeds=runs(grid)
        for color_id in first:
            color=pal[color_id-1]
            group=[r[:4] for r in seeds if r[4]=='#'+color.hex()]
            owners=[None]*len(group)
            final=[q for q in tuples[:-repair_count] if q[4:]==color]
            for j,q in enumerate(final):
                x,y,w,h=q[0],q[1],q[2]+1,q[3]+1
                for i,(a,b,c,d) in enumerate(group):
                    if owners[i] is None and x<=a and y<=b and a+c<=x+w and b+d<=y+h:
                        owners[i]=j
            opened=0
            for owner in owners:
                assert owner is not None and owner<=opened
                if owner==opened:
                    instructions.append(0)
                    opened+=1
                else:
                    instructions.append(opened-owner)
            assert opened==len(final)
        packed.extend(instructions)
        packed.extend(len(instructions).to_bytes(2,'little'))
    packed.append(colors)
    if zopfli:
        from zopfli.zlib import compress
        data=compress(bytes(packed),numiterations=30)[2:-4]
    else:
        data=zlib.compress(bytes(packed),9,wbits=-15)
    assert zlib.decompress(data,-15)==packed
    return base64.b64encode(data).decode()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('evidence',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--zopfli',action='store_true')
    p.add_argument('--guide',action='store_true')
    a=p.parse_args()
    entries=source(a.evidence/'indexed-art.json.gz')['poses']
    layers=source(a.evidence/'layers.json.gz')
    trials=source(a.evidence/'view-trials.json.gz')
    result={}
    for pose,t in trials.items():
        sel=t['selected']
        method=next(v for v in t['experiments'][sel['candidate']]['methods'] if v['method']==sel['method'])
        result[pose]=encode(entries[pose],layers[pose],method['repairs'],a.zopfli,a.guide)
    a.output.write_text(json.dumps(result))
