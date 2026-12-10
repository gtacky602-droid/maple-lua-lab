"""Observe WD03 through the production Lua frame path at three quality settings."""
import json
from experience import LEVELS
from runtime import ROOT, native, runtime

lua, core = runtime()
spec = next(b for b in json.loads((ROOT/'content/weekly-boss-spawns.json').read_text(encoding='utf8'))['weeklyBosses'] if b['controller']=='dvalin')
state = core.new(12)
core.action(state, 'story_start')
core.grantExp(state, LEVELS[19]['maple_reference_total_exp_to_reach'], 'quest')
core.enterStoryNode(state,'mond-town')
core.action(state,'story_accept:dvalin-weekly-commission')
core.enterStoryNode(state,'dvalin-sky-arena')
dragon = state.weeklySlots[spec['id']]
dragon.phase = 'combat'
dragon.cast = lua.table_from(dict(move=spec['moves']['WD03'],tick=0,seen=[{},{},{}],bolts={},dir=1), recursive=True)
state.actors[2].hp = 0
actor = state.actors[1]
actor.x, actor.y, actor.ground = 436,480,True
empty = lua.table()
head = native(core.dvalinWeeklyArt.head)
report=[]
ticks = [39,75,90,130,180,232,257]
for tick in range(1, max(ticks)+1):
    core.step(state,1/60,empty)
    if tick not in ticks: continue
    record={'tick':tick,'hp':actor.hp,'beamX':dragon.cast.beamX,'commands':{}}
    for mode,profile in [('sprite','legacy'),('rect','legacy'),('rect','h32c16')]:
        f=core.frame(state,mode,profile)
        record['commands'][mode+'/'+profile]=f.commands
        if mode=='sprite':
            draw=native(f.draws)
            heads=[d for d in draw if d.get('source')==head['source'] and d.get('box')==head['box']]
            assert len(heads)==1
            record['headX'],record['headY']=heads[0]['x'],heads[0]['y']
            record['bodyTiles']=sum(d.get('source')==core.dvalinWeeklyArt['breath-body'].source for d in draw)
            if 90<=tick<234:
                beam=[d for d in draw if d.get('kind')=='rect' and d.get('w')==76 and d.get('h')==90]
                assert any(abs(d['x']+38-record['beamX'])<.001 and d['y']==390 for d in beam)
    report.append(record)
assert report[0]['bodyTiles']==report[-1]['bodyTiles']==1
assert all(r['bodyTiles']>1 for r in report[1:-1])
assert report[1]['headY']<report[0]['headY']<report[-2]['headY']
assert report[3]['headX']!=report[-2]['headX']
(ROOT/'evidence/dvalin-wd03-body.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')

