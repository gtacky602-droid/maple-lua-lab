"""Index runtime move IDs, available reference sheets and existing frame evidence."""
import argparse
import json
import re
from pathlib import Path
from hashlib import sha256

ROOT=Path(__file__).resolve().parents[1]
def content(name):
    return json.loads((ROOT/'content'/f'{name}.json').read_text(encoding='utf8'))

# Prefixes identify the supplied concept sheets without renaming the originals.
SHEETS={
    'andrius':'アンドリアス北風の王狼','dvalin':'トワリン風魔龍','childe':'タルタリヤ','azhdaha':'若陀龍王',
    'signora':'淑女','raiden':'雷電将軍','shouki':'正機の神','apep':'緑源','narwhal':'呑星の鯨',
    'knave':'召使','primal_fire':'蝕まれし','false_moon':'偽月の','heretic':'左道の',
    'farka':'ファルカ','beidou':'北斗','wanderer':'放浪者の','capitano':'隊長','xbalanque':'シュバランケ',
    'rerir':'レリル','ronova':'ロノヴァ'}
# Track this body-motion pass separately from older work recorded in each arena.
WEEKLY_REVIEW={
    'dvalin':('WD03 WD06', '広域ブレスと巨大風弾に翼・首の姿勢を追加。R456で順12の中継と床終端を確認。'),
    'andrius':('WA10', 'R514で3回の咆哮の床風紋と、左右・中央の色を収録Luaで確認。原神ソロは未確認。'),
    'shouki':('WN01 WN02', '順13の巨腕はR458で確認。属性別の床煙と可動部の初回表示は実機未確認。'),
    'raiden':('WR10 WR11 WR11.sweep WR13 WR15', '順15の巨大形態で腕の動きを確認。斬線・雷柱と接触境界の全コマ照合は未完。'),
    'azhdaha':('WZ09', 'R460で形態移行の角・前肩・樹尾を確認。R467で19技の危険表示を判定と照合した。WZ02・04の本体の踏み込みは素材との照合が残る。'),
    'childe':('WC04', '水刃の払いはR460の通常・近接回転分岐を確認。WC01の射撃準備とWC03の水刃発射を照合。'),
    'signora':('', 'WS01・02の氷槍の着地点と炎形態の羽ばたき。'),
    'apep':('', 'WP03・04の出現位置と、頭部が地表へ出る時点。'),
    'narwhal':('', 'WV01・02・04で飛び込み前の背、着水と残る波紋。'),
    'knave':('', 'WK01・03の手持ちの鎌と投射中の鎌の分離。'),
    'primal_fire':('WG01 WG02', 'WG01の紫翼の発射とWG02の橙翼の振り下ろしを収録Luaで照合。WG03以降は個別未確認。'),
    'false_moon':('', 'WM01・02の移動前後の月輪と、腕から残る斬線。'),
    'heretic':('', 'R459の投射体変更後にWH01・02の本体の門・射出姿勢を照合。'),
    'game_before_gate':('WT01 WT02 WT04', 'R505で既存配色の駒王と城駒・跳馬・戦車を比較。原神での視認性が残る。'),
    'surveyor':('TS01 TS03 TS04 TS07', 'R504で測距器、振り子、水面パルスを確認。原神での視認性が残る。'),
    'loom':('LW01 LW03 LW04', 'R506で左右の送り糸・中央の結び目を確認。原神での視認性が残る。')}
EXTRA_NODES={'narwhal':['narwhal-inner-echo'],'false_moon':['nod-false-moon-rift']}
# Move IDs use the runtime names. A combined PNG has a separate brief for each half.
EFFECT_REQUESTS = {
    "andrius": {11: "WA10"},
    "dvalin": {12: "WD03"},
    "shouki": {13: "WN01 WN02", 25: "WN02"},
    "game_before_gate": {14: "WT01 WT02 WT04"},
    "raiden": {15: "WR10 WR11 WR11.sweep WR13 WR15", 26: "WR11"},
    "surveyor": {16: "TS01 TS03 TS04 TS07"},
    "loom": {17: "LW01 LW03 LW04"},
    "rerir": {18: "RR01 RR02", 24: "RR09 RR13"},
    "ronova": {19: "RN05 RN08"},
    "azhdaha": {20: "WZ02 WZ04 WZ04.infused"},
    "primal_fire": {21: "WG02"},
    "signora": {22: "WS07 WS14"},
    "beidou": {23: "baited quiet"},
}

def effect_references(sheet_dir):
    receipt = json.loads((ROOT/"evidence/priority4-sheets/inventory.json").read_text(encoding="utf8"))
    by_order = {}
    for item in receipt["files"]:
        if item["group"] != "priority4":
            continue
        source = sheet_dir / item["file"]
        if not source.exists():
            continue  # A checkout can still index an earlier, smaller sheet delivery.
        digest = sha256(source.read_bytes()).hexdigest()
        if digest != item["sha256"]:
            raise ValueError(f"Reference changed since receipt: {source.name}")
        for order in item["requestOrders"]:
            if order in by_order:
                raise ValueError(f"Duplicate reference for order {order}")
            by_order[order] = {"file": source.name, "sha256": digest, "order": order}
    return by_order

def inventory(sheet_dir):
    by_order = effect_references(sheet_dir)
    roster=content('encounters')['encounters']
    weekly={b['id']:b for b in content('weekly-boss-spawns')['weeklyBosses']}
    stygian=content('stygian-matches')['matches']
    requested={b['id'] for b in content('stygian-encounters')['encounters']}
    assert requested==set(stygian)
    records={k:content(k+'-recorded-scenes') for k in ['weekly','stygian']}
    bosses=[]
    for row in roster:
        kind=row['kind']
        if kind not in records: continue
        if kind=='weekly':
            boss=weekly[row['id']]
            key=boss['controller']
        else:
            key=row['id'].removeprefix('stygian-')
            boss=stygian[key]
        pattern=SHEETS.get(key)
        matches=[p for p in sheet_dir.glob(pattern+'*.png') if '（順' not in p.name] if pattern else []
        assert len(matches)==int(bool(pattern)),(key,matches)
        sheet=matches[0] if matches else None
        moves=dict(boss.get('moves',{}))
        if not moves:
            doc=ROOT/'docs/stygian-motion-v1'/f'{key.upper()}.md'
            for move,title in re.findall(r'^## ([A-Z]{2}[0-9]{2}) (.+)$',doc.read_text(encoding='utf8'),re.M):
                moves[move]={'title':title}
        assert moves,key
        sources=list(ROOT.glob((kind+'-'+key.replace('_','-'))+'*.lua'))
        if key=='game_before_gate': sources=list(ROOT.glob('weekly-gate*.lua'))
        assert sources,key
        nodes=[boss['node'],*EXTRA_NODES.get(key,[])]
        frames={}
        for node in nodes:
            for view,cap in records[kind].get(node,{}).get('views',{}).items():
                if cap.get('move'):
                    frames.setdefault(cap['move'],[]).append({'node':node,'view':view,'tick':cap.get('moveTick'),'label':cap.get('label')})
        effect_sheets = {}
        for order, target_ids in EFFECT_REQUESTS.get(key, {}).items():
            for move in target_ids.split():
                if move not in moves:
                    raise ValueError(f"Unknown move {key}/{move} in request {order}")
                if order in by_order:
                    effect_sheets.setdefault(move, []).append(by_order[order])
        entries=[]
        for move,m in moves.items():
            entry={'move':move,'name':m.get('title',m.get('name',move))}
            entry['recordedViews']=frames.pop(move,[])
            sheets = effect_sheets.get(move, [])
            if sheets:
                entry['effectSheet'] = sheets[0]
                if len(sheets) > 1:
                    entry['supplementalEffectSheets'] = sheets[1:]
            # Keep spawn windows separate from damage windows. Some collisions are resolved in Lua.
            for field in ['kind','pose','lock','locks','windows','warning','mark','launches','projectiles','shots','floors','shapes']:
                if m.get(field) not in (None,[]): entry[field]=m[field]
            entries.append(entry)
        bosses.append({'encounter':row['id'],'controller':key,'kind':kind,'name':row['name'],
           'sheet':sheet.name if sheet else None,'sheetSHA256':sha256(sheet.read_bytes()).hexdigest() if sheet else None,
           'luaSources':sorted(p.name for p in sources),'nodes':nodes,'moves':entries,
           'otherRecordedStates':frames})
        if kind=='weekly':
            checked,next_check=WEEKLY_REVIEW[key]
            bosses[-1]['bodyMotionReview']={'candidateMoveIds':checked.split(),'remaining':next_check}
    return bosses

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('sheets',type=Path)
    bosses=inventory(parser.parse_args().sheets)
    target=ROOT/'evidence/weekly-stygian-move-art-index.json'
    target.write_text(json.dumps(bosses,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for b in bosses:
        print(b['controller'],len(b['moves']),sum(bool(m['recordedViews']) for m in b['moves']))
