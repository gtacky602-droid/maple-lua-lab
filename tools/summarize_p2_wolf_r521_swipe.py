"""Compare the merged R521 warning in paired frozen P2 Chrome fights."""
from collections import Counter
import gzip
import json
from p2_wolf_r521_swipe import OUT, mark

def read(file):
    return json.loads(gzip.decompress(file.read_bytes()))

def summary(r):
    cues=[c for c in r['cues'] if c['move']=='WA01']
    assert cues and all(c['decided']-c['seen']==24 and c['delivered']-c['decided']==15 for c in cues)
    events=r['terminalEvents']
    returned=any(e['kind']=='return' for e in events)
    after=r['afterEnd']
    returnedAfter=any(e['kind']=='return' for e in after['events'])
    outcome=r['end']
    cause=r['cause']
    if returned:
        outcome='loss'
        cause=next(e['skill'] for e in reversed(events) if e['kind']=='hurt')
        assert after['returns']>0
    hp_from_hits=r["first"]["hp"]-sum(r["damage"].values())
    if r["bossHP"] is not None:assert r["bossHP"]==hp_from_hits
    return dict(bossHPFromDamageEvents=hp_from_hits,result=outcome,rawResult=r['end'],cause=cause,seconds=r['tick']/60,bossHP=r['bossHP'],
                party=[0,0] if returned else r['party'],rawParty=r['party'],returnInTerminal=returned,returnAfterTerminal=returnedAfter,
                observedEndEvents=events,afterEnd=after,swipeCues=cues,hits=dict(Counter(e['source'] for e in r['taken'])),
                swipeByActor=dict(Counter(e['actor'] for e in r['taken'] if e['source']=='WA01')),bladeContacts=r['bladeHits'] or [])

def main():
    rows=[]
    for f in sorted((OUT/'r521').glob('*.gz')):
        r=read(f)
        old=read(OUT/'r518'/f.name)
        sealed=read(OUT.parent/'blade-lock26/oneway'/f.name)
        assert all(old[k]==sealed[k] for k in ('damage','taken','end','tick','party','bossHP'))
        assert all(old[k]==r[k] for k in ('policyBeforeTerminalGuard','first','seed','reaction','lag','style','route','bladeLock','policySha256'))
        a,b=summary(old),summary(r)
        assert all(c['shade']=='#74ddff' and 36<=c['castTick']<=38 for c in a['swipeCues'])
        assert all(c['shade']=='#a0e9fb' and 1<=c['castTick']<=3 for c in b['swipeCues'])
        rows.append(dict(hp=r['first']['hp'],index=r['index'],seed=r['seed'],r518=a,r521=b))
    assert len(rows)==4
    capture=read(next((OUT/'capture-r521').glob('*.gz')))
    original=read(OUT/'r521'/next((OUT/'capture-r521').glob('*.gz')).name)
    assert all(capture[k]==original[k] for k in ('taken','damage','tick','cause','party','exitEvent','afterEnd'))
    for tick in [3,36,60]:
        frame=read(OUT/'captures'/f'r521-{tick}.json.gz')
        zone=mark(frame)
        assert zone and zone['shade']==('#a0e9fb' if tick<60 else '#ffdfa1')
        assert zone['bounds'][2:]==[410,480]
        assert not mark(read(OUT/'captures'/f'r518-{tick}.json.gz'))

    (OUT/'comparison.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
    lines=['# 凍結P2でWA01の前足攻撃をR521の予告で受ける','',
           'WA01で全滅していた一方向退避の4組を、同一のseed・装備・HP・操作方策で旧版とR521の両方から再生した。WA08は両方26コマ、WA04は両方24コマで固定。試験で差し替えたのは前足攻撃の描画。元のP2のWA01.lockは36、向きは詠唱開始時に決まり、攻撃判定の60〜71コマと基礎威力には手を加えていない。','',
           'R521の表示は高さ70pxの淡青色の外枠。y410の上辺、床の下辺、左右の縦線、床の短線が実際の描画に揃ったときに検知した。反応24コマと入力遅延15コマ、3コマごとの描画取得。旧床線は36→入力到着75、R521は1コマ目から表示され初観測3→到着42。判定開始60に対する入力猶予は−15から18コマになった。','',
           '|狼HP|seed通番|WA01被弾 旧→新|観測した詠唱回数 旧→新|結果 旧→新|秒 旧→新|狼の残HP 旧→新|',
           '|---:|---:|---:|---:|---|---:|---:|']
    def end(r):
        return {'win':'勝利','loss':'全滅 '+str(r['cause']),'censored':'観測打切'}[r['result']]
    def hp(r):
        return format(r['bossHPFromDamageEvents'],',')+'（与ダメ集計）' if r['bossHP'] is None else format(r['bossHP'],',')
    for row in rows:
        a,b=row['r518'],row['r521']
        lines.append(f"|{row['hp']:,}|{row['index']}|{a['hits'].get('WA01',0)}→{b['hits'].get('WA01',0)}|{len(a['swipeCues'])}→{len(b['swipeCues'])}|{end(a)}→{end(b)}|{a['seconds']:.2f}→{b['seconds']:.2f}|{hp(a)}→{hp(b)}|")
    lines+=['','元の4戦と旧版の再走で全被弾・与ダメ・戦闘コマ・終端の両者HPと狼HPが一致した。終端と、その直後の入力なし3コマを別々に保存し、両者KOに続く帰還イベントと帰還後の回復HPを区別した。帰還が同じ応答に入り狼HPが直接取得できない3戦は、初期HPから狼への全実与ダメを差し引いた。直接読めた5戦でも同じ集計と完全一致した。','',
            'この4組は機械方策の比較で、人の勝率と採用HPの判断は保留。原神での実機確認は未実施。','',
            '[詠唱別の観測と入力到着・技別/両者別の被弾・終端イベント](comparison.json)・[描画差分](source-r521/overlay.patch)・[基準の4戦](../blade-lock26/README.md)。','',
            '再現は `python tools/p2_wolf_human_trials.py --swipe-display r521 --blade-plan oneway --blade-lock 26 --dash-display r518 --hp 90100 --style regular --reaction 24 --lag 15 --indices 1851 1852`。表示は `r518` と `r521` のそれぞれ、HP145700も同じ条件を使う。']
    total=lambda variant,skill:sum(r[variant]['hits'].get(skill,0) for r in rows)
    exits=sum(int(r['r521']['returnInTerminal'] or r['r521']['returnAfterTerminal']) for r in rows)
    lines+=['',f"4戦のWA01被弾は計{total('r518','WA01')}回から{total('r521','WA01')}回へ。新予告の4戦で終端または直後の3コマに帰還を記録したのは{exits}件。",'',
            '[3コマの予告](captures/r521-3.png)・[36コマでの従来表示](captures/r518-36.png)・[60コマの攻撃中](captures/r521-60.png)・[Web描画とスクリーンショットの対応](captures/frames.json)。']
    if all(r['r521']['cause']=='WA08' for r in rows):
        finals=[r['r521']['bladeContacts'][-1] for r in rows]
        assert all(h['remaining']==0 and h['y']==480 and h['boltY']==452 for h in finals)
        lines+=['','新予告の4戦とも最終被弾はWA08の1本目。手動の北斗が床y480にいる状態で、低い刃（中心y452）が96〜97コマに接触した。この比較は元のWA01全滅4件と同じ一方向の歩行を使っている。別に試したWA08の点線ジャンプを同時に採用した場合の結果は未計測。']
    (OUT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf8')

if __name__=='__main__':main()
