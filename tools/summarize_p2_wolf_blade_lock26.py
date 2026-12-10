"""Compare matched frozen P2 replays with a single restored standard WA08 warning tick."""
from collections import Counter
import json
from pathlib import Path
from summarize_p2_wolf_blade import OUT as FROZEN, read

OUT=FROZEN.parent/"blade-lock26"

def first_cast(row):
    samples=row['blades']
    start=samples[0]['tick']-samples[0]['cast']
    return [s for s in samples if s['tick']-s['cast']==start]

def evidence(row):
    cast=first_cast(row)
    mark=next(s for s in cast if s['view']['bands'].get('452'))
    first_contact=next(s for s in cast if s['cast']>=96)
    arrival=mark['cast']+row['reaction']+row['lag']
    receipt=next(s for s in cast if s['cast']>arrival)
    aid=mark['view']['active']
    first_origin=cast[0]['tick']-cast[0]['cast']
    all_hits=row['bladeHits'] or []
    early_hits=[h for h in all_hits if round(h['time']*60)-h['cast']==first_origin and h['cast']<186]
    hits=Counter(1 if h['cast']<186 else 2 if h['cast']<276 else 3 for h in all_hits)
    events=row.get('exitEvent') or []
    returned=any(e['kind']=='return' for e in events)
    cause=row['cause']
    result=row['end']
    terminal_party=row['party']
    if returned:
        # C.checkPartyDefeat emits the only 'return' event after confirming both actors are KO.
        assert row['bossHP'] is None and len([e for e in events if e['kind']=='return'])==1
        cause=next(e['skill'] for e in reversed(events) if e['kind']=='hurt')
        result='loss'
        terminal_party=[0,0]
    return dict(rawTerminal=row['end'],rawPartyAfterBatch=row['party'],returned=returned,exitEvent=events,seen=mark['cast'],seenAt=mark['tick'],painted=mark['view']['bands'],actor=aid,poseAtMark=mark['poses'][aid-1],
                delivery=arrival,firstAppliedFrame=receipt['cast'],input=receipt['keys'],actions=receipt['actions'],
                poseAfterInput=receipt['poses'][aid-1],actorAtFirstWave=first_contact['poses'][aid-1],
                firstWaveHits=early_hits,allHits=all_hits,hits=[hits[i] for i in (1,2,3)],casts=len(set(s['tick']-s['cast'] for s in row['blades'])),
                result=result,seconds=row['tick']/60,death=cause,remaining=row['bossHP'],party=terminal_party)

def main():
    rows=[]
    for plan in ('observe','oneway','cuejump'):
        old=OUT/'cuejump60' if plan=='cuejump' else FROZEN/plan
        for f in sorted(old.glob('*.gz')):
            a,b=read(f),read(OUT/plan/f.name)
            assert all(a[k]==b[k] for k in ('seed','first','lag','reaction','route','style'))
            assert a.get('policyBeforeTerminalGuard',a['policySha256'])==b.get('policyBeforeTerminalGuard',b['policySha256'])
            assert b['bladeLock']==26 and a.get('bladeLock',60)==60
            A,B=evidence(a),evidence(b)
            assert A['seen']==60 and B['seen']==27 and B['delivery']==66
            lhs,rhs=first_cast(a),first_cast(b)
            assert lhs[0]['tick']==rhs[0]['tick'] and lhs[0]['poses']==rhs[0]['poses']
            firstChange=next((y['cast'] for x,y in zip(lhs,rhs) if x['cast']==y['cast'] and (x['keys'],x['actions'])!=(y['keys'],y['actions'])),None)
            rows.append(dict(index=b['index'],hp=b['first']['hp'],plan=plan,seed=b['seed'],policy=b['policySha256'],
                             firstChangedInputEndsAtCastTick=firstChange,raw=plan+'/'+f.name,lock60=A,lock26=B))
    captures=OUT/'capture-replay'
    for file in captures.glob('*.gz'):
        replay,sealed=read(file),read(OUT/'cuejump'/file.name)
        assert all(replay[k]==sealed[k] for k in ('end','taken','damage','tick','bladeHits','party','bossHP'))
    assert len(rows)==12
    (OUT/'comparison.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
    labels={'observe':'元の高台移動','oneway':'範囲外へ退いて停止','cuejump':'点線を見てジャンプ・退避'}
    lines=['# 北風の三刃の予告を26コマにしたP2通し戦','',
           '同じP2の狼、装備、北斗同行、2種のseed、反応24コマと入力遅延15コマで比較した。WA08の予告を固定する時刻だけを、凍結版の60から標準R518に収録されている26へ、各試験の一時Luaで変更した。3発の発射は96・186・276コマ、基礎威力18、全体408コマのまま。両方の版で同じ入力方策を使い、方策のハッシュ、初めてWA08が始まったときの両者の位置とHP、装備、乱数を照合した。','',
           '画面は3コマに1回読むため、26コマ表示を27コマで観測した。入力到着は66、以後の実移動を最初に観測できるのは69コマ。60コマ表示の対照は到着99。中央の床刃が発生する96コマまでの余裕は−3から30コマになった。入力は表示されたレーンを見てからだけ送った。','',
           '|方策|狼HP|seed通番|最初の低刃の被弾 60→26|全戦の低1・高2・低3被弾 60→26|終端 60→26|秒 60→26|残り狼HP 60→26|',
           '|---|---:|---:|---:|---|---|---|---|']
    def outcome(r):
        return {'loss':'全滅 '+str(r['death']),'censored':'観測打切','win':'勝利'}[r['result']]
    for r in rows:
        a,b=r['lock60'],r['lock26']
        counts=lambda x:'/'.join(map(str,x['hits']))
        remaining=lambda x: format(x['remaining'],',') if x['remaining'] is not None else '取得不能'
        lines.append(f"|{labels[r['plan']]}|{r['hp']:,}|{r['index']}|{len(a['firstWaveHits'])}→{len(b['firstWaveHits'])}|{counts(a)}→{counts(b)}|{outcome(a)}→{outcome(b)}|{a['seconds']:.2f}→{b['seconds']:.2f}|{remaining(a)}→{remaining(b)}|")
    count_return=sum(r['lock26']['returned'] for r in rows)
    if count_return:
        lines+=['',f"予告26の{count_return}戦では、3コマ分の応答に北斗の最終被弾と帰還が同時に含まれた。core.luaのcheckPartyDefeatは両者KOを確認してからHPを戻し、returnイベントを発行する。全滅に計上し、帰還後の回復HPと帰還直前に読めなかった狼HPをJSONで区別した。"]
    for plan in labels:
        grp=[r for r in rows if r['plan']==plan]
        clear=sum(not r['lock26']['firstWaveHits'] for r in grp)
        wins=sum(r['lock26']['result']=='win' for r in grp)
        lines+=['',f"{labels[plan]}では、予告26の初回の低刃を{clear}/4戦で無傷通過。通し戦の勝利は{wins}/4戦。"]
    lines+=['','既存の一方向の歩行は、予告を早く読んでも最初から送っていた右キーが続いた。HP90,100・1851の一例では、96コマのx393で、歩行だけなら足元y480・北斗HP145。点線を見て通常ジャンプを足すと同じx393でも足元y360.83・HP206で通過した。','',
            '[予告直後のWeb画面](captures/cuejump-27.png)・[入力到着後](captures/cuejump-69.png)・[初刃が発生した96コマ](captures/cuejump-96.png)。']
    lines+=['','同じ2種のseedでの操作試験で、仮想の人間勝率や採用HPは未確定。PAUSEや無敵付与、与ダメの上書き、原神への取り込みは行っていない。','',
            '[各初弾時の北斗の位置・HP・実入力・全被弾](comparison.json)・[凍結側の全ログ](../blade-followup/README.md)。',
            '','再現は `python tools/p2_wolf_human_trials.py --blade-plan oneway --blade-lock 26 --dash-display r518 --hp 145700 --style regular --reaction 24 --lag 15 --indices 1851 1852`。予告60の既存ログはそのまま比較に使う。HP90,100と方策 `observe` も同じ条件。追加の `cuejump` は `--blade-lock 60` と `26` の両方で実施。']
    (OUT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf8')

if __name__=='__main__':main()
