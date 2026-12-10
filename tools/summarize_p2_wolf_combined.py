"""Report the preregistered Andrius holdout separately from the four development fights."""
from collections import Counter
import gzip
import json
from math import sqrt
from pathlib import Path
from statistics import mean, median

OUT=Path(__file__).resolve().parents[1]/"evidence/p2-wolf-human-policy/combined-r521"

def read(file):return json.loads(gzip.decompress(file.read_bytes()))

def trial(file):
    r=read(file)
    checks=r['inputCheck']
    assert all(checks[k]==0 for k in ('opposite','jumpDrop','overlap'))
    decisions=checks['cueDecisions']
    for d in decisions:
        assert d['decided']==d['seen']+r['reaction'] and d['delivered']==d['decided']+r['lag']
    first={}
    for label in ('claw','blade'):
        choices=[x for x in decisions if x['intent']==label]
        if choices:first[label]=choices[0]
    assert 1<=first['claw']['cast']<=3 and first['claw']['shade']=='#a0e9fb'
    if 'blade' in first:assert 26<=first['blade']['cast']<=28 and first['blade']['bands']['452']
    lost=[e for e in r['terminalEvents'] if e['kind']=='return']
    tail=r['afterEnd']
    result='loss' if lost else r['end']
    death=next((e['skill'] for e in reversed(r['terminalEvents']) if e['kind']=='hurt'),None) if lost else r['cause']
    hits=Counter(e['source'] for e in r['taken'])
    remaining=r['first']['hp']-sum(r['damage'].values())
    if r['bossHP'] is not None:assert remaining==r['bossHP']
    harm=[dict(t=e['t'],source=e['source'],actor=e['actor'],value=e['v']) for e in r['taken']]
    return dict(seed=r['seed'],index=r['index'],hp=r['first']['hp'],reaction=r['reaction'],lag=r['lag'],policy=r['policySha256'],
                end=result,death=death,seconds=r['tick']/60,bossRemaining=remaining,hpDirect=r['bossHP'],hits=dict(hits),firstCues=first,
                cues=dict(Counter(e['intent'] for e in decisions)),packets=checks['packets'],suppressed=checks['repeated'],opposite=checks['opposite'],
                injuries=harm,terminalEvents=r['terminalEvents'],nextFrame=tail,overlap=checks['overlap'],jumpDrop=checks['jumpDrop'],returned=bool(lost or any(e['kind']=='return' for e in tail['events'])),path=file.relative_to(OUT).as_posix())

def main():
    plan=json.loads((OUT/'preregistered.json').read_text())
    groups={key:[trial(p) for p in sorted((OUT/key).glob('*.gz'))] for key in ('development','holdout')}
    capture=next((OUT/'capture-replay').glob('*.gz'))
    raw=read(capture);development=read(OUT/'development'/capture.name)
    assert all(raw[k]==development[k] for k in ('policySha256','end','tick','bossHP','damage','taken','inputCheck'))
    assert raw['end']=='win' and any(e['kind']=='kill' and e['target']==29020101 for e in raw['terminalEvents'])
    assert len(groups['development'])==4 and len(groups['holdout'])==18
    all_rows=groups['development']+groups['holdout']
    assert len({r['policy'] for r in all_rows})==1
    assert {r['index'] for r in groups['development']}==set(plan['development'])
    assert {r['seed'] for r in groups['holdout']}==set(plan['holdoutSeeds'].values())
    lines=['# アンドリアスの爪と北風の三刃を同じ戦闘で読む','',
           '画面に出た爪の外枠（R521）と三刃の点線（WA08予告26）を使い、どちらも反応24コマを待ってから通常入力を送った。点線と刃を認識した場合は、一般の高台移動で指定した左右・ジャンプ・降下をクリアし、三刃の退避とジャンプを優先する。攻撃ボタンと技能入力は維持。1回の送信に同じアクションが2個入った場合は最初の1個を残す。ジャンプを押す操作と、ジャンプの高さを保つ長押しは別の操作。','',
           '## 開発に使った2シード','',
           '|狼HP|seed通番|反応＋遅延|爪・三刃の被弾|終端|秒|終端狼HP|',
           '|---:|---:|---:|---|---|---:|---:|']
    def label(r):
        return {'win':'勝利','loss':'全滅 '+str(r['death']),'censored':'観測打切'}[r['end']]
    for r in groups['development']:
        lines.append(f"|{r['hp']:,}|{r['index']}|{r['reaction']}＋{r['lag']}|{r['hits'].get('WA01',0)}／{r['hits'].get('WA08',0)}|{label(r)}|{r['seconds']:.2f}|{r['bossRemaining']:,}|")
    reference=json.loads((OUT.parent/'swipe-r521/comparison.json').read_text(encoding='utf8'))
    blade_reference=json.loads((OUT.parent/'blade-lock26/comparison.json').read_text(encoding='utf8'))
    for r in groups['development']:
        a=next(i['r521'] for i in reference if (i['hp'],i['index'])==(r['hp'],r['index']))
        b=next(i['lock26'] for i in blade_reference if i['plan']=='cuejump' and (i['hp'],i['index'])==(r['hp'],r['index']))
        r['previousClawOnly']=dict(end=a['result'],death=a['cause'],seconds=a['seconds'],hits=a['hits'])
        r['previousBladeOnly']=dict(end=b['result'],death=b['death'],seconds=b['seconds'],hits=b['hits'])
    lines+=['','同じ4組で爪だけ早く読んだ前回は全4戦がWA08で全滅、点線ジャンプだけの前回は全4戦がWA07で全滅。両方を使った今回の結果は上表に示した。']
    lines+=['','## 未使用3シードでの遅延比較','',
            '206個の既存証拠ファイルを照合してから、seed・計測条件・操作方策を固定した。各遅延に同じ3種を使った対応比較。同じseedの戦闘乱数から始める。平均勝利秒は勝利した試行だけに対して計算した。','',
            '|狼HP|入力遅延|勝／全滅／打切|全戦の中央値（秒）|平均勝利秒|三刃に到達|爪／三刃の総被弾|全滅時の技|',
            '|---:|---:|---|---:|---:|---:|---|---|']
    cell_totals=[]
    for hp in plan['hp']:
        for lag in plan['pairedInputLagTicks']:
            rs=[r for r in groups['holdout'] if (r['hp'],r['lag'])==(hp,lag)]
            assert len(rs)==3
            wins=[r['seconds'] for r in rs if r['end']=='win']
            outcomes=Counter(r['end'] for r in rs)
            completed=len(wins)+outcomes['loss']
            if completed:
                p=len(wins)/completed
                z=1.959964
                denominator=1+z*z/completed
                center=(p+z*z/(2*completed))/denominator
                radius=z*sqrt(p*(1-p)/completed+z*z/(4*completed*completed))/denominator
                interval=[max(0,center-radius),min(1,center+radius)]
            else:interval=None
            cell_totals.append(dict(hp=hp,lag=lag,wins=len(wins),losses=outcomes['loss'],censored=outcomes['censored'],reachedWA08=sum('blade' in r['firstCues'] for r in rs),wilson95Completed=interval,meanWinningSeconds=mean(wins) if wins else None))
            deaths=Counter(r['death'] for r in rs if r['end']=='loss')
            lines.append(f"|{hp:,}|{lag}|{len(wins)}／{outcomes['loss']}／{outcomes['censored']}|{median(r['seconds'] for r in rs):.2f}|{format(mean(wins),'.2f') if wins else '—'}|{sum('blade' in r['firstCues'] for r in rs)}/3|{sum(r['hits'].get('WA01',0) for r in rs)}／{sum(r['hits'].get('WA08',0) for r in rs)}|{', '.join(f'{k}×{v}' for k,v in deaths.items()) or '—'}|")
    groups['holdoutCells']=cell_totals
    n=sum(r['packets'] for r in all_rows); duplicate=sum(sum(r['suppressed'].values()) for r in all_rows)
    claw_times=sorted({r['firstCues']['claw']['cast'] for r in all_rows})
    blade_times=sorted({r['firstCues']['blade']['cast'] for r in all_rows if 'blade' in r['firstCues']})
    progress=[(h,l,[r for r in groups['holdout'] if (r['hp'],r['lag'])==(h,l)]) for h in plan['hp'] for l in plan['pairedInputLagTicks']]
    timeline_groups=[]
    for h,l,cohort in progress:
        patterns={tuple((e['source'],e['actor'],round(e['t']*60)) for e in r['injuries']) for r in cohort}
        distinct=len(patterns)
        timeline_groups.append(dict(hp=h,lag=l,uniqueIncomingTimelines=distinct,trials=len(cohort)))
    groups['holdoutIncomingPatterns']=timeline_groups
    claw_text='・'.join(map(str,claw_times))
    blade_text='・'.join(map(str,blade_times))
    lines+=['',f"全22戦で入力判断は{n:,}回。爪と三刃の同時表示、左右同時押し、ジャンプと降下の同時送信はいずれも0件。同じ送信内で除いた重複アクションは{duplicate}件。爪の初検出は技{claw_text}コマ、三刃に到達した戦闘での点線の初検出は技{blade_text}コマ。各決定時刻・配達時刻・キャラクター・実際の操作は生ログの inputCheck.cueDecisions に収録している。",'',
            '各セルは3戦。JSONに勝敗確定分のWilson 95%区間も収録した。3種の固定seedと1種類の通常プレイヤー方策の結果で、人が操作したときの勝率と狼HPの採用は未確認。原神の実機は未使用。','',
            '[実験前に固定した入力・シード](preregistered.json)・[全22戦の結果と入力](comparison.json)・[爪のみ](../swipe-r521/README.md)・[点線ジャンプのみ](../blade-lock26/README.md)。']
    lines+=['','[同じ開発シードでの爪の初表示](captures/claw.png)・[低い刃とジャンプ](captures/jump.png)・[討伐時のWebキャンバス](captures/kill.png)。281.8秒で討伐した戦闘を撮影用に再走し、全被弾・与ダメージ・入力・killイベントを照合した。','',
            '再現は `python tools/p2_wolf_human_trials.py --swipe-display r521 --blade-plan cuejump --blade-lock 26 --dash-display r518 --hp 90100 --style regular --reaction 24 --lag 15 --indices 936501 936502 936503`。HPと遅延の全条件は事前登録ファイルに記載。']
    lines[2:2]=['普通の腕前・標準装備の独立試験18戦は1勝17全滅。勝利は狼HP90,100・遅延15コマの281.05秒だった。同じ条件の開発シードでも281.80秒で1勝した。遅延30コマの6戦はすべてWA03で54.40秒に全滅し、三刃の回避を試す段階まで到達しなかった。','']
    (OUT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    (OUT/'comparison.json').write_text(json.dumps(groups,indent=2)+'\n',encoding='utf8')

if __name__=='__main__':main()
