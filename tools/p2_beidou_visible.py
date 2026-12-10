"""Observe Beidou's actual drawn outlines and delay inputs issued by the Chrome controller."""
from pathlib import Path

from measure_web_boss_combat import Quiet


def screen(result):
    guard=False
    stripes=[]
    for d in result.get('draws',()):
        if d.get('kind')!='rect':
            continue
        if d.get('color')=='#4d3954' and d['w']==100 and d['h']==6:
            guard=True
        if d.get('color') in ('#f68f81','#b298be','#dfb6ff') and d['h']==3 and d['w']>=50:
            stripes.append(d)
    # A warning has upper and lower horizontal edges with exactly the same span.
    zones=[]
    for d in stripes:
        for lower in stripes:
            if (d['x'],d['w'],d['color'])!=(lower['x'],lower['w'],lower['color']):
                continue
            if lower['y']-d['y']>=40:
                lo=d['x']+result.get('camera',0)
                zones.append([lo,lo+d['w'],d['y'],lower['y']+3])
    return {'guard':guard,'zones':zones}


class BeidouFrame(Quiet):
    def send_json(self,status,result,ranking_cookie=None,*,frame=False):
        if frame and result.get('endgameRun'):
            result['endgameRun']['visibleBeidou']=screen(result)
        super().send_json(status,result,ranking_cookie,frame=frame)


def human_driver(script,reaction,delay,escape):
    folder=Path(__file__).parent
    start=script.index('  function plan(f, boss, a){')
    end=script.index('  while (true) {',start)
    policy=(folder/'p2_beidou_visible.js').read_text(encoding='utf8')
    policy=policy.replace('DASH_ALLOWED','true' if escape in ('dash','dash-jump') else 'false')
    policy=policy.replace('JUMP_LOW','true' if escape=='dash-jump' else 'false')
    script=script[:start]+policy+'\n'+script[end:]
    old='Math.min(timingProfile ? 3 : 6,maxTicks-elapsedTicks)'
    assert script.count(old)==1
    script=script.replace(old,'Math.min(3,maxTicks-elapsedTicks)')
    start=script.index('    if (decisionTicks) {\n')
    end=script.index('    if(timingProfile && bossId==="xbalanque")',start)
    script=script[:start]+'''    screens.push({tick:elapsedTicks, actor:a.hp>0?a:ally, x:f.boss?.x, cue:v.visibleBeidou});
    while(screens.length>1 && screens[1].tick<=elapsedTicks-reaction) screens.shift();
    const seen=screens[0];
    if(seen.tick<=elapsedTicks-reaction && seen.cue) plan(seen);
    else {input={};actions=[];}
'''+script[end:]
    marker='return {bossId,kind,skill,gear,party,seed,elapsedTicks,outcome,'
    assert script.count(marker)==1
    script=script.replace(marker,'return {observations,reaction,lag,bossId,kind,skill,gear,party,seed,elapsedTicks,outcome,')
    transport=(folder/'andrius_delay_transport.js').read_text(encoding='utf8')
    return f'async opts=>{{const lag={delay},reaction={reaction};'+transport+';const result=await ('+script+')(opts);return {...result,deliveries,deliveredActions};}'
