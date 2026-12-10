"""Attribute individual hits to the actor, lane and actual input in paired WA08 runs."""
from collections import Counter
import gzip
import json
from pathlib import Path
from p2_wolf_blade_probe import OUT

def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))

def one(path):
    r=read(path)
    raw_hits=r['bladeHits'] or []
    assert len(raw_hits)==sum(e['source']=='WA08' for e in r['taken'])
    if r['bladePlan'] in ('retreat','oneway'):
        assert all(0<=left<right<=960 for s in r['blades'] for left,right in s['view']['bands'].values())
    hits=[]
    for h in raw_hits:
        t=round(h['time']*60)
        start=t-h['cast']
        samples=[s for s in r['blades'] if start<=s['tick']<=t+2 and s['tick']-s['cast']==start]
        mark=next(s for s in samples if s['view']['bands'].get('452'))
        movements=[dict(fromTick=s['cast']-2,toTick=s['cast'],keys=s['keys'],actions=s['actions'],pose=s['poses'][h['actor']-1]) for s in samples if s['actions'] or (s['cast']>=h['cast']-12)]
        arrival=mark['cast']+r['reaction']+r['lag']
        hits.append(dict(**h,stageTick=t,firstMark=mark['cast'],earliestArrival=arrival,
                         margin=h['cast']-arrival,observation=mark['view'],
                         lane='high' if h['boltY']==355 else 'low',
                         pulse=1 if h['cast']<186 else 2 if h['cast']<276 else 3,
                         controlled=h['active']==h['actor'],inputs=movements[-12:]))
    return dict(name=path.name,plan=r['bladePlan'],hp=r['first']['hp'],index=r['index'],end=r['end'],
                seconds=r['tick']/60,cause=r['cause'],bossHP=r['bossHP'],party=r['party'],hits=hits,
                wa04=sum(x['source']=='WA04' for x in r['taken']),wa05=sum(x['source']=='WA05' for x in r['taken']))

def main():
    rows=[]
    for base in sorted((OUT/'observe').glob('*.gz')):
        a,b=read(base),read(OUT.parent/'dash-display/r518'/base.name)
        assert all(a[k]==b[k] for k in ('taken','damage','first','end','tick','bossHP','party'))
        for plan in ('observe','retreat','oneway'):
            rows.append(one(OUT/plan/base.name))
    capture=read(next((OUT/'capture').glob('*.gz')))
    observed=read(OUT/'observe'/next((OUT/'capture').glob('*.gz')).name)
    assert all(capture[k]==observed[k] for k in ('bladeHits','taken','damage','end','tick','bossHP','party'))
    assert len(rows)==12
    (OUT/'comparison.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
    lines=['# 北風の三刃で全滅した4戦の追試','',
           '元の4戦でWA08を受けた8回はすべて手動操作中の北斗だった。最終被弾は3戦が上段の2発目、1戦が床の1発目。旅人は最終被弾より前に戦闘不能になっている。旧4戦と観測付きリプレイで全被弾、攻撃別与ダメ、両者と狼の終端HP・経過コマが一致した。','',
           '比較条件はP2のWA08予告60コマ、WA05はR517表示、WA04はR518の描画と固定24。原神の標準版ではWA08の予告を26コマに早めている。今回の4戦は#470の同一の実験設定で再生した。入力の反応24コマ、キュー15コマ、Web描画の取得間隔3コマ。','',
           '## 実際に入力できる時間','',
           '3本は低・高・低の順。床はy480、高台の接地はy356.8。低い刃の中心はy452、高い刃はy355で、順に96〜156、186〜246、276〜336コマを飛ぶ。本試験の画面には60コマで2段の点線が出た。入力が届くのは最速99、物理が進むのは100から。床の発射地点で96〜97に重なる場合、最初の合図を見てからのこの反応条件では間に合わない。186の高刃に対しては入力到着から87コマある。実物の風刃を待つ場合、2本目が発射地点で当たるまでの余裕は0コマ。','',
           '元4戦の上段での致死時は北斗x120、足元y398.75で空中。高刃はx129.17、中心y355。上下の接触条件は足元より50px上までと、刃の半径16px。下をくぐるには足元がy421以上、上へ抜けるにはy339以下が必要で、y398.75は接触範囲内。床の致死時は北斗x151.5、y480、刃x148.5。予告が出た60コマに北斗x193.5、到着前の84コマはx172.5で、先に投入された左入力で発射地点へ近づいた。','',
           '## 全戦の終端','',
           '|狼HP|seed通番|回避方策|結果|戦闘秒|終端の狼HP|低1／高2／低3の被弾|',
           '|---:|---:|---|---|---:|---:|---:|']
    names={'observe':'元の高台移動','retreat':'近い端・ジャンプ／降下','oneway':'端を越えてから停止'}
    for r in rows:
        n=Counter(h['pulse'] for h in r['hits'])
        end={'loss':'全滅 '+str(r['cause']),'win':'勝利','censored':'観測打切'}[r['end']]
        lines.append(f"|{r['hp']:,}|{r['index']}|{names[r['plan']]}|{end}|{r['seconds']:.2f}|{r['bossHP']:,}|{n[1]}／{n[2]}／{n[3]}|")
    for plan in names:
        group=[r for r in rows if r['plan']==plan]
        upper=sum(sum(h['lane']=='high' for h in r['hits']) for r in group)
        lower=sum(sum(h['lane']=='low' for h in r['hits']) for r in group)
        terminal=sum(r['end']=='loss' and r['cause']=='WA08' for r in group)
        lines+=['',f"{names[plan]}の4戦で、床の刃に計{lower}回、高い刃に計{upper}回当たった。WA08で全滅したのは{terminal}戦。"]
    lines.extend(['','短いHPの退避比較では、最終詠唱186コマで北斗x225・足元y361.97、降下キーが届いていた。まだ高さだけでは重なる位置でも、横方向が刃の射程外で2発目を回避した。201コマで足元y421.55まで降りた。その後反転し、276コマに床の3発目を受けた。'])
    lines.extend(['','端へ退く方策では実際の画面に見える緑の点線の端を読み、近い外側を選ぶ。最初の比較は点を通り越すと反転する。次の比較は一方向に歩いて80pxの間隔を取り停止する。ジャンプ・降下・左右は通常入力を通し、通常の与ダメやHPを維持した。固定2種から人の勝率や狼HPの採用値を推定するには追加の観測がいる。','',
                  '[被弾直前の位置・操作対象・実HP・直近の入力](comparison.json)・[元の4戦](../dash-display/README.md)・[固定10地点での操作可能時間](../../p2-andrius-late-cues/README.md)・[通常のWebキャンバスでの表示](captures/frames.json)。'])
    lines.extend(['','[96コマ・低い刃で北斗が被弾したWeb画面](captures/hit-96.png)・[186コマ・高い刃で北斗が戦闘不能になったWeb画面](captures/hit-186.png)。画像は同じ戦闘で保存した全描画をラボのChromeキャンバスで再表示した。','',
                  '再現は `python tools/p2_wolf_human_trials.py --dash-display r518 --blade-plan observe --hp 90100 --style regular --reaction 24 --lag 15 --indices 1851 1852`。方策を `observe`・`retreat`・`oneway`、HPを90100・145700で比較する。画面記録の追加再走は `capture` と90100の1851。'])
    (OUT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf8')

if __name__=='__main__':main()
