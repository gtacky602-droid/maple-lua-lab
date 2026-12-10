"""Rank unmeasured attack responses; keep authored timing distinct from observed cue lead."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'evidence/boss-geometry'
def read(path):return json.loads(path.read_bytes())

# Meanings of named (non-card-keyed) damage constants come from the respective
# runtime call sites. Unknown variant branches keep a null value.
SPECIAL={
'false_moon':{'WM08':'shock','WM12':'sentence','WM13':'pulse','WM15':'inner'},
'heretic':{'WH18':'failure','WH16':'mimic','WH17':'mimic','WH02':'projectile','WH03':'projectile','WH09':'projectile','WH15':'mimic'},
'game_before_gate':{'WT16':'catastrophe','WT17':'catastrophe'},
'primal_fire':{'WG15':'catastrophe','WG05':'wave','WG14':'wave'},
'rerir':{'RR09':'collapse','RR13':'collapse'}}
MEASURED={
'knave':'WK01 WK02 WK05 WK06 WK10 WK14 WK15 WK18',
'dvalin':'WD01 WD05 WD06','andrius':'WA10','surveyor':'TS01 TS02 TS04 TS05 TS06 TS07 TS09','childe':'WC05 WC10',
'azhdaha':'WZ02 WZ04 WZ04.infused WZ05 WZ05.cryo WZ05.electro WZ09 WZ12 WZ12.cryo',
'signora':'WS06 WS07 WS14',
'raiden':'WR05 WR05.triple WR10 WR11 WR11.sweep WR12 WR13 WR14 WR15','apep':'WP12 WP16 WP17','shouki':'WN15 WN16','narwhal':'WV05 WV07 WV11',
'primal_fire':'WG14 WG15','game_before_gate':'WT01 WT08 WT13 WT15 WT16 WT17','false_moon':'WM02 WM03 WM04 WM05 WM06 WM07 WM08 WM09 WM10 WM12','heretic':'WH02 WH03 WH07 WH08 WH09 WH12 WH13 WH15 WH16 WH17 WH18',
'capitano':'CP01 CP02 CP03 CP04 CP05 CP06 CP07 CP08 CP09','ronova':'RN04 RN05 RN06 RN07 RN08 RN11 RN12','xbalanque':'XB01 XB02 XB03 XB04 XB05 XB06 XB07 XB07-A XB07-B XB07-C XB08','farka':'FK07','rerir':'RR09 RR13',
'wanderer':'WD06','beidou':'baited quiet'}
PROTECTED={'ronova':{'RN05','RN06','RN08'}}
ESCAPE={'RN05':'確定した線の外へ移動','RN06':'魂の捜索','RN08':'魂の捜索と門の通過'}
# A condition that downs a character is independently proven in the verdict movement audit.
def build():
    weekly=read(ROOT/'content/weekly-boss-spawns.json')['weeklyBosses']
    matches=read(ROOT/'content/stygian-matches.json')['matches']
    weekly_by={b['controller']:b for b in weekly}
    geometry=read(E/'results.json')
    refreshed=read(E/'capitano-close/geometry/results.json')['casts']+read(E/'xbalanque-r471/geometry/results.json')['casts']+read(E/'surveyor-pendulum/geometry/results.json')['casts']+read(E/'heretic-first-projectiles/geometry/results.json')['casts']+read(E/'heretic-ice-walls/geometry/results.json')['casts']+read(E/'surveyor-columns/geometry/results.json')['casts']
    keys={r['move'] for r in refreshed}
    geometry['casts']=[r for r in geometry['casts'] if r['move'] not in keys]+refreshed
    cards={}
    for path in [*sorted((ROOT/'docs/weekly-boss-v1').glob('MANIFEST*.json')),ROOT/'docs/stygian-motion-v1/MANIFEST.json']:
        for row in read(path)['entries']:
            cards[row['boss'],row['id']]=row
    rows=[]
    for ident,coverage in geometry['coverage'].items():
        category,boss=ident.split('/')
        cfg=weekly_by[boss] if category=='weekly' else matches[boss]
        moves=dict(cfg.get('moves',{}))
        if boss=='xbalanque':
            chain=moves['XB07']
            for variant,pattern in chain['variants'].items():
                moves['XB07-'+variant]=dict(title=chain['title']+' '+variant,
                    children=[child['key'] for child in pattern['children']])
            moves['XB07']=dict(chain,children=sorted({child['key'] for p in chain['variants'].values() for child in p['children']}))
        keys=set(coverage)|set(moves)|{k for b,k in cards if b==boss}
        for key in keys:
            meta=cards.get((boss,key),{})
            move=moves.get(key,{})
            damage=move.get('damage')
            damage=damage if isinstance(damage,(int,float)) else None
            source='moves.'+key+'.damage' if damage is not None else None
            if boss=='xbalanque' and move.get('children'):
                damage=max(moves[child]['damage'] for child in move['children'])
                source='max child base damage: '+','.join(move['children'])
            named=cfg.get('damage',{})
            alias=SPECIAL.get(boss,{}).get(key,key)
            if alias in named:
                damage=named[alias];source='damage.'+alias
            if damage is None and boss=='knave' and move.get('windows'):
                damage=cfg.get('baseDamage');source='baseDamage'
            if damage is None and boss=='heretic' and move.get('windows'):
                damage=named['base'];source='damage.base'
            if damage is None and boss=='false_moon' and key in ('WM02','WM03','WM04','WM05','WM06','WM07'):
                damage=named['base'];source='damage.base'
            if damage is None and boss=='primal_fire' and move.get('windows'):
                damage=named['default'];source='damage.default'
            if damage is None and boss=='game_before_gate' and move.get('windows'):
                damage=named['normal'];source='damage.normal'
            if not isinstance(damage,(int,float)):damage=None;source=None
            windows=meta.get('active_windows',move.get('windows',[])) or []
            scheduled=min((w[0] for w in windows if isinstance(w,list) and w and isinstance(w[0],int)),default=None)
            # Several bosses share WD01–WD06 identifiers. Use the boss-specific coverage map.
            known=coverage.get(key) or boss=='xbalanque' and key.startswith('XB07-') and coverage.get('XB07')
            selected=[a for a in geometry['casts'] if known and (a['move']==key or a['move'].startswith(key+'-'))]
            gaps=[segment['start']-segment['preceding_warning_start'] for a in selected for segment in a.get('hit_periods',[]) if segment.get('preceding_warning_start') is not None]
            if boss=='game_before_gate' and key=='WT01':
                proof=read(E/'gate-king-steps/r496-steps.json')['cells'][0]
                known=not read(E/'gate-king-steps/stage.json')['geometry']['failedFrames']
                gaps=[tick-cue for (tick,_),cue in zip(proof['hits'],proof['cues'])]
            if boss=='game_before_gate' and key in ('WT08','WT13','WT15'):
                proof=read(E/'gate-ring-landings'/'r498'/key/'contacts.json')
                known=not read(E/'gate-ring-landings/stage.json')['geometry']['failedFrames']
                gaps=[row['start']-row['cue'] for row in proof if row['action'] is None]
            hard=key in PROTECTED.get(boss,set())
            status='six_input_conditions' if key in MEASURED.get(boss,'').split() else 'unmeasured_input'
            if key in ('WT16','WT17') and 'failure_window' in move:
                scheduled=move['failure_window'][0]
            if status=='unmeasured_input' and not move and meta.get('kind')=='state':status='state_requires_mapping'
            level=0 if hard else 1 if damage is not None and damage>=60 else 2 if damage is not None and damage>=40 else 3 if damage is None and windows else 4 if damage else 5
            # Native stage and Web both round individual outgoing attack inputs before actor defenses.
            mode_damage={}
            if category=='stygian' and damage is not None and not hard:
                for mode in cfg['modes']:
                    scale=mode['attackScale'] if 'attackScale' in mode else mode['damageScale']
                    mode_damage[mode['id']]=int(damage*scale+.5)
            rows.append(dict(encounter=ident,move=key,title=meta.get('title') or move.get('title') or move.get('name'),rank_band=level,
                 outgoing_damage_by_mode=mode_damage or None,
                 hard_down=hard,failure_condition=ESCAPE.get(key) if hard else None,
                 damage=damage,damage_key=source,authored_first_active=scheduled,measured_cue_lead_ticks=min(gaps,default=None),
                 input_coverage=status,geometry=bool(known)))
    rows.sort(key=lambda r:(r['rank_band'],r['measured_cue_lead_ticks'] if r['measured_cue_lead_ticks'] is not None else 100000,-(r['damage'] or 0),r['encounter'],r['move']))
    return rows

if __name__=='__main__':
    rows=build()
    assert len({r['encounter'] for r in rows})==23 and len({(r['encounter'],r['move']) for r in rows})==len(rows)
    (E/'risk-ranking.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(len(rows),'cards and mechanics across 23 encounters')
