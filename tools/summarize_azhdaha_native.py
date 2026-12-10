"""Require all 19 casts, all 60 Hz frames, unchanged hit masks, and no foreground downgrade."""
import argparse
import hashlib
import json
from pathlib import Path

def read(p):return json.loads(p.read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('base',type=Path);p.add_argument('overlay',type=Path);p.add_argument('evidence',type=Path)
    p.add_argument('--shards',nargs='+',type=Path)
    args=p.parse_args()
    e=args.evidence
    if args.shards:
        d=dict(limit=5504,stride=1,moves={})
        for shard in args.shards:
            part=read(shard)
            assert part['limit']==d['limit'] and part['stride']==d['stride']
            assert not set(part['moves']).intersection(d['moves'])
            d['moves'].update(part['moves'])
    else:
        d=read(e/'results.json')
    old=read(e/'baseline/geometry.json')['casts'];new=read(e/'aligned/geometry.json')['casts']
    assert len(d['moves'])==19 and d['stride']==1 and len(old)==len(new)==38
    assert all((a['move'],a['facing'],a['per_tick_hit_boxes_sha256'])==(b['move'],b['facing'],b['per_tick_hit_boxes_sha256']) for a,b in zip(old,new))
    assert all(v['pass'] for v in new)
    out=dict(casts={},limit=d['limit'],baseline_scripts={},candidate_scripts={})
    for name in ('MapleLogic010.lua','MapleView.lua'):
        out['baseline_scripts'][name]=digest(args.base/name)
        target=args.overlay/name
        out['candidate_scripts'][name]=digest(target if target.exists() else args.base/name)
    for key,cases in d['moves'].items():
        assert len(cases)==4
        frames=next(v['compositor'] for v in cases if v['compositor'])
        assert len(frames)==cases[0]['frames'] and [v[0] for v in frames]==list(range(len(frames)))
        assert all(row['frames']==len(frames) for row in cases)
        assert all(v[2][0]>=v[1][0] and max(v[1][1],v[2][1])<=d['limit'] for v in frames),key
        assert all(v[2][3]<=v[1][3] for v in frames),key
        out['casts'][key]=dict(frames=len(frames),max_before=max(v[1][1] for v in frames),
            max_after=max(v[2][1] for v in frames),min_width=min(v[2][0] for v in frames),
            raw640_before=max(v[1][2] for v in frames),raw640_after=max(v[2][2] for v in frames),
            hp_cases_with_hits=sum(bool(row['hp_changes']) for row in cases))
    v=list(out['casts'].values())
    out.update(composited_frames=sum(x['frames'] for x in v),state_frames=sum(x['frames'] for x in v)*4,
        peak=max(x['max_after'] for x in v),min_remaining=d['limit']-max(x['max_after'] for x in v),
        min_width=min(x['min_width'] for x in v),width_downgrades=0,
        per_tick_hit_mask_equality_cases=len(new),geometry_active_frames=sum(len(c['active_frames']) for c in new))
    if args.shards:
        (e/'results.json').write_text(json.dumps(d,separators=(',',':'))+'\n',encoding='utf8')
    (e/'summary.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf8')
