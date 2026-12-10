"""Bind quarry measurements to the exact high-tier stage, parent and packed regression receipts."""
import argparse,gzip,hashlib,json
from pathlib import Path

def read(p):
    return json.loads(p.read_bytes())

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',type=Path);parser.add_argument('parent',type=Path)
    parser.add_argument('evidence',type=Path)
    parser.add_argument('--watchtower',action='store_true')
    a=parser.parse_args()
    receipt=read(a.stage.parent/'evidence'/f'{a.stage.stem}-build.json')
    assert hashlib.sha256(a.stage.read_bytes()).hexdigest()==receipt['sha256']
    assert hashlib.sha256(a.parent.read_bytes()).hexdigest()==receipt['baseSha256']
    assert receipt['loadTier']=='high' and receipt['readbackScripts']==57
    assert receipt['changedScripts']==(['MapleLogic005'] if a.watchtower else ['MapleLogic005','MapleView'])
    root=a.stage.parent/'evidence'/a.stage.stem
    tests={k:read(root/f'{k}-regression'/'summary.json') for k in ['field','weekly']}
    assert all(v['status']=='passed' for rows in tests.values() for v in rows.values())
    ordinary=read(root/'ordinary-regression.json')
    assert (len(tests['field']),len(tests['weekly']),len(ordinary['areas']),ordinary['matchingFrames'])==(50,16,7,175)
    assert not ordinary['differences']
    geometry=read(a.evidence/'comparison.json')
    assert geometry['frames']==1100 and geometry['projectionComparisons']==(1680 if a.watchtower else 1260)
    assert geometry['pixelRunDiffs']==geometry['uiWriteDiffs']==0
    assert all(row['minimumWidth']==640 and row['maxFitted']<=5504 for row in geometry['poses'].values())
    natural=json.loads(gzip.decompress((a.evidence/'natural.json.gz').read_bytes()))
    assert len(natural)==1100 and any(row[1]!='offscreen' for row in natural)
    cache=read(a.evidence/'cache-memory.json')
    assert len(cache)==(8 if a.watchtower else 6) and all(row['widths']==38 and row['oneWidth640RowCopies']<=1200 for row in cache)
    if a.watchtower:
        records=json.loads(gzip.decompress((a.evidence/'frames.json.gz').read_bytes()))
        for pose,counts in geometry['warmRowCopies'].items():
            rows=[r for r in records if r[1]==pose]
            shields={r[10] for r in rows}
            assert len(shields)==1 and shields<={725,758}
            assert max(counts)+max(shields)<=1200
            assert all(r[5]-r[6]==r[4]-1 for r in rows)
        contacts=read(a.evidence/'normal-contacts.json')
        fight=json.loads(gzip.decompress((a.evidence/'normal-fight.json.gz').read_bytes()))
        assert len(contacts)==72 and any(r[5]<r[4] for r in contacts) and any(r[5]==r[4] for r in contacts)
        assert len(fight)==1100 and fight[0][2]==45 and fight[-1][2]==0 and fight[-1][7]>fight[0][7]
    out={'build':{k:v for k,v in receipt.items() if k!='scriptHashes'},'parentBytes':a.parent.stat().st_size,'standardBytes':a.stage.stat().st_size,'deltaBytes':a.stage.stat().st_size-a.parent.stat().st_size,'regressions':{**tests,'ordinary':ordinary}}
    (a.evidence/'release.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':main()
