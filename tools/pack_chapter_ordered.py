"""Encode the six approved ordered rectangle streams without altering a tuple."""
import argparse, base64, gzip, json, zlib
from pathlib import Path

def encode(entry, repairs=None):
    source=zlib.decompress(base64.b64decode(entry['data']),-15)
    rows=[source[i:i+7] for i in range(0,len(source),7)]
    palette=list(dict.fromkeys(r[4:] for r in rows))
    planes=[[r[i] for r in rows] for i in range(4)]
    planes.append([palette.index(r[4:]) for r in rows])
    if repairs is not None:
        split=len(rows)-repairs
        indices=sorted(range(len(rows)),key=lambda i:(rows[i][1],rows[i][0]))
        def group(i):
            return len(palette) if i>=split else palette.index(rows[i][4:])
        assert sorted(indices,key=group)==list(range(len(rows)))
        positions=[rows[i][1]*entry['width']+rows[i][0] for i in indices]
        jumps=[v-last for v,last in zip(positions,[0]+positions[:-1])]
        planes=[[v%256 for v in jumps],[v//256 for v in jumps],
                [rows[i][2] for i in indices],[rows[i][3] for i in indices],
                [palette.index(rows[i][4:])+(len(palette) if i>=split else 0) for i in indices]]
    flags=0
    payload=bytearray()
    for i,values in enumerate(planes):
        delta=[(v-last)%256 for v,last in zip(values,[0]+values[:-1])]
        if len(zlib.compress(bytes(delta),9))<len(zlib.compress(bytes(values),9)):
            values=delta
            flags|=1<<i
        payload.extend(values)
    data=bytes([len(palette),flags])+len(rows).to_bytes(2,'little')+b''.join(palette)+payload
    return base64.b64encode(zlib.compress(data,9,wbits=-15)).decode()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('layers',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--trials',type=Path,help='Use stable spatial order and the protected repair suffix.')
    args=p.parse_args()
    source=json.loads(gzip.decompress(args.layers.read_bytes()))
    repairs={}
    if args.trials:
        trials=json.loads(gzip.decompress(args.trials.read_bytes()))
        for pose,trial in trials.items():
            choice=trial['selected']
            methods=trial['experiments'][choice['candidate']]['methods']
            repairs[pose]=next(m['repairs'] for m in methods if m['method']==choice['method'])
    args.out.write_text(json.dumps({k:encode(v,repairs.get(k)) for k,v in source.items()}))
