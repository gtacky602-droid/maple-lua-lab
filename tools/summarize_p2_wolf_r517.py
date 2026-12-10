"""Compare independently full-runned baseline and R517 from the same P2 opening."""
import gzip
import json
from collections import Counter
from pathlib import Path
from summarize_p2_wolf_human_policy import OUT
def trial(p):return json.loads(gzip.decompress(p.read_bytes()))
def compare():
    folder=OUT/'spin-display'
    rows=[]
    for f in sorted((folder/'r517').glob('*.gz')):
        control=folder/'baseline'/f.name
        old,new=trial(control),trial(f)
        frozen=trial(OUT/'trials'/f.name)
        assert old['first']==new['first']==frozen['first']
        assert old['end']==frozen['end'] and old['tick']==frozen['tick'] and old['damage']==frozen['damage'] and old['taken']==frozen['taken']
        assert [r['seed'] for r in [old,new]]==[frozen['seed']]*2
        detail={}
        for k,r,color in [('baseline',old,'#74ddff'),('r517',new,'#85e5ff')]:
            first=[e for e in r['cues'] if e['move']=='WA05']
            assert first and first[0]['shade']==color and all(e['decided']-e['seen']==r['reaction'] and e['delivered']-e['decided']==r['lag'] for e in first)
            assert first[0]['castTick'] in (range(54,57) if k=='baseline' else range(1,4)),first[0]
            detail[k]=dict(end=r['end'],seconds=r['tick']/60,hpRemaining=r['bossHP'],party=r['party'],cause=r['cause'],hitsBySource=dict(Counter(e['source'] for e in r['taken'])),spinCues=first,damage=r['damage'])
        rows.append(dict(index=new['index'],hp=new['first']['hp'],style=new['style'],reaction=new['reaction'],lag=new['lag'],route=new.get('route','return'),**detail))
    (folder/'comparison.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    lines=['# P2凍結版にR517の回転予告だけを重ねた比較','',
        '一時コピーに#495の青い矩形と床の短線の描画関数を加えた。P2凍結版のWA05.lockは54、標準R516の床線は24。ここで比べたのは凍結版54コマと、動作・威力・HPを維持したR517の1コマ表示。青い上下線・両側の垂直線・床の短線が揃った画面で初めて新予告を読み、以降の判断と送信は同一の方策を使用した。実機は未確認。','',
        '|通番|狼HP|方策|反応＋遅延|旧→新の初観測（技コマ）|旧→新の初入力配達（戦闘コマ）|旧の結果と秒|新の結果と秒|旧→新のWA05被弾回数|',
        '|---:|---:|---|---:|---:|---:|---|---|---:|']
    for r in rows:
        a,b=r['baseline'],r['r517'];x,y=a['spinCues'][0],b['spinCues'][0]
        route='高台維持' if r['route']=='retained' else '再接近'
        en=lambda q:{'win':'勝','loss':'敗','censored':'観測打切'}[q['end']]
        lines.append(f"|{r['index']}|{r['hp']:,}|{route}|{r['reaction']}＋{r['lag']}|{x['castTick']}→{y['castTick']}|{x['delivered']}→{y['delivered']}|{en(a)} {a['seconds']:.2f}|{en(b)} {b['seconds']:.2f}|{a['hitsBySource'].get('WA05',0)}→{b['hitsBySource'].get('WA05',0)}|")
    lines+=['','初入力配達は予告を読んで送った入力がゲームに届く戦闘コマ。その時点ですでに高台にいる場合は、移動キーや立ち位置が変わらない場合もある。各旧版再生は凍結本表と実HP・全被弾・与ダメ・終了コマが一致した。','',
        '[各回転の時刻、対象・与ダメ・死因](comparison.json)・[読み込んだLuaの差分](overlay.patch)・[ソースハッシュ](overlay-source.json)。']
    (folder/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
if __name__=='__main__':compare()
