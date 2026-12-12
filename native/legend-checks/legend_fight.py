"""Reach, fight and win each local legend of a region group in the packed Lua, then save and restore.

usage: legend_fight.py <stage> <lab> <group>
For each legend arena of the group (native/legend-scenery.mjs GROUPS, content/boss-arena-index.json):
- reach: from the first listed entrance node, stand at that exit and take story_nearby_portal
  (entrances with a quest condition are entered with enterStoryNode and reported);
- scenery: the view picks main's arena scene file there (MapleView sceneryFile);
- fight: the player stands in the arena with full HP while the legend runs its own casts for 15 s; then every 30
  ticks one physical hit (resolveCast, attack max(60, 3 x level)) is aimed at each live body until all bodies are down;
- win/record/save: the slot is cleared (manual rechallenge) or respawning, s.endgame.bosses has the
  legend, and the checkpoint keeps both through validate_save and restore.
Writes evidence/<stage>/legend-fight-<group>.json; fails if any legend fails.
"""
import json, subprocess, sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
stage, lab, group = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
sys.path.insert(0, str(ROOT.parent / 'maple-native-r394-companion-ai'))
import verify
verify.ROOT = ROOT
R393 = ROOT.parent / 'maple-native-r393-companion-ai'
driver = ROOT.parent / 'maple-native-r382-four-attack-cues' / 'verify.py'
read_text = Path.read_text
coding = """
archiveHooks={}
archivePush={}
function script:RegisterServerSignalHandler(name,handler) archiveHooks[name]=handler end
function script:UnregisterServerSignalHandler(name) archiveHooks[name]=nil end
function game.ServerSignal(name)
 local msg={name=name,args={}}
 function msg:AddInt(x) self.args[#self.args+1]=x end
 function msg:AddIntList(x) self.args[#self.args+1]=x end
 function msg:AddString(x) self.args[#self.args+1]=x end
 function msg:SendSignal() archivePush[#archivePush+1]=self end
 return msg
end
"""
def inject(file, *a, **k):
    o = read_text(file, *a, **k)
    return o.replace('ctx=lua.eval(', f'lua.execute({coding!r})\nctx=lua.eval(') if file == driver else o
with patch.object(Path, 'read_text', inject):
    ctx, lua = verify.get(stage)
lua.execute("archiveHooks.Maple_ArchiveLoaded('',{0,0})")
sys.path.insert(0, str(R393 / 'work/legacy-lab'))
from runtime import native
from savegame import validate_save
from experience import LEVELS

rows = json.loads(subprocess.check_output(['node', '--input-type=module', '-e', f'''
const sc=await import({json.dumps((lab / 'native/legend-scenery.mjs').as_uri())});
console.log(JSON.stringify(sc.legendScenes({json.dumps(str(lab))},sc.GROUPS[{json.dumps(group)}]).map(r=>({{node:r.node,name:r.name,file:r.file}}))));
'''], text=True, encoding='utf8'))
arenas = {a['node']: a for a in json.loads((lab / 'content/boss-arena-index.json').read_text(encoding='utf8'))['フィールド・地方伝説']}
specs = {s['node']: s for s in json.loads((lab / 'content/field-boss-spawns.json').read_text(encoding='utf-8-sig'))['fieldBosses']}

# MapleView's local sceneryFile, found through upvalues of functions reachable from ctx.
scenery_file = lua.eval(r'''function(ctx)
 local seen={}
 local function scanf(f,d)
  if seen[f] or d>12 then return end seen[f]=true
  for i=1,250 do local n,v=debug.getupvalue(f,i); if not n then break end
   if n=='sceneryFile' and type(v)=='function' then return v end
   if type(v)=='function' then local r=scanf(v,d+1) if r then return r end end
  end
 end
 local function walk(t,d) if seen[t] or d>4 then return end seen[t]=true
  for _,v in pairs(t) do
   if type(v)=='function' then local r=scanf(v,0) if r then return r end
   elseif type(v)=='table' then local r=walk(v,d+1) if r then return r end end
  end
 end
 return walk(ctx,0)
end''')(ctx)
assert scenery_file, 'sceneryFile not found'

fight = lua.eval(r'''function(ctx,sceneryFile,node,from,exitX,exitY,level,exp,id)
 local C=ctx.C
 local idle={}
 math.randomseed(11)
 local s=C.new(12)
 C.action(s,'story_start');C.grantExp(s,exp,'quest')
 local r={}
 local a=s.actors[1]
 if from then
  C.enterStoryNode(s,from)
  a.x,a.y,a.vy,a.ground=exitX,exitY,0,exitY==480
  C.step(s,1/60,idle)
  local p=C.frame(s).storyNearbyPortal
  r.portalTo=p and p.to; r.portalReason=p and p.reason
  C.action(s,'story_nearby_portal')
  for _=1,600 do if s.story.node==node or not s.lift then break end C.step(s,1/60,idle) end
  if s.lift then for _=1,math.ceil((s.lift.seconds or 0)*60)+5 do C.step(s,1/60,idle) end end
  r.reached=s.story.node==node
 end
 if s.story.node~=node then C.enterStoryNode(s,node) end
 r.node=s.story.node
 local f=C.frame(s,'sprite','h64c32')
 r.scene=sceneryFile(f)
 s.actors[2].hp=0
 local slot=s.fieldSlots and s.fieldSlots[id]
 if not slot then r.error='no field slot' return r end
 local bodies=function()
  local t={}
  local b=slot.enemy
  if b.fieldMembers then for _,m in ipairs(b.fieldMembers) do t[#t+1]=m end else t[#t+1]=b end
  if b.fieldPartner then t[#t+1]=b.fieldPartner end
  for _,e in ipairs(s.enemies) do if e.fieldBoss==id and e~=b then local seen=false for _,x in ipairs(t) do if x==e then seen=true end end if not seen then t[#t+1]=e end end end
  return t
 end
 local moves,hurt,hits={},0,0
 -- Walk up to the legend (inside its notice range) and wait there.
 a.x=slot.enemy.home-250;a.y=480;a.vy=0;a.ground=true
 local startHp=slot.enemy.maxhp
 r.bodies=#bodies()
 for t=1,60*400 do
  local live={}
  for _,e in ipairs(bodies()) do if e.hp>0 then live[#live+1]=e end end
  if slot.phase=='cleared' or slot.phase=='respawn' then break end
  if #live>0 and t%30==0 and t>=900 then
   for _,e in ipairs(live) do
    a.x=e.x-(e.dir or e.facing or -1)*0-60;a.y=480;a.vy=0;a.ground=true
    C.resolveCast(s,{id=1,atk=math.max(60,level*3),x=e.x-50,y=e.y,dir=1,range=125,limit=4,mult=1,element='physical',color='#fff0ac',gain=1})
    hits=hits+1
   end
  end
  local before=a.hp
  C.step(s,1/60,idle)
  if a.hp<before then hurt=hurt+1 end
  a.hp=a.maxhp
  if slot.cast and slot.cast.move then moves[slot.cast.move.id]=true end
  for _,e in ipairs(bodies()) do local c=e.fieldCast or e.cast if c and c.move then moves[c.move.id]=true end end
 end
 local list={} for k in pairs(moves) do list[#list+1]=k end table.sort(list)
 r.bossHp=slot.enemy.hp;r.moves=list;r.playerHurtTicks=hurt;r.hits=hits;r.phase=slot.phase;r.maxhp=startHp
 r.recorded=s.endgame and s.endgame.bosses and s.endgame.bosses[id]~=nil
 r.state=s
 return r
end''')

report, failed = {}, []
import os
for row in rows:
    if os.environ.get('ONLY') and row['node'] != os.environ['ONLY']: continue
    node = row['node']
    spec, arena = specs[node], arenas[node]
    entrance = arena['entrances'][0]
    level = spec['level']
    exp = LEVELS[min(level, 200) - 1]['maple_reference_total_exp_to_reach']
    conditional = 'condition' in entrance
    r = fight(ctx, scenery_file, node, entrance['from'], entrance['x'], entrance.get('y', 480), level, exp, spec['id'])
    s = r.state
    out = {k: (list(r[k].values()) if k == 'moves' and r[k] is not None else r[k]) for k in
           ('bossHp', 'reached', 'portalTo', 'portalReason', 'node', 'scene', 'bodies', 'moves', 'playerHurtTicks', 'hits', 'phase', 'recorded', 'error')}
    out.update(name=row['name'], id=spec['id'], expectedScene=row['file'], entrance=entrance['from'], conditional=conditional)
    problems = []
    if out['error']: problems.append(out['error'])
    if not conditional and not out['reached']: problems.append('not reached through the entrance')
    if out['scene'] != row['file']: problems.append('scene ' + str(out['scene']))
    if out['phase'] not in ('cleared', 'respawn'): problems.append('not won: ' + str(out['phase']))
    if not out['recorded']: problems.append('no boss record')
    if not out['moves']: problems.append('no casts seen')
    if not problems:
        saved = validate_save(native(ctx.C.checkpoint(s)))
        boss = saved.get('fieldBosses', {}).get(spec['id'])
        rec = saved.get('endgame', {}).get('bosses', {}).get(spec['id'])
        restored = ctx.C.restore(lua.table_from(saved, recursive=True), 12)
        back = restored.endgame and restored.endgame.bosses and restored.endgame.bosses[spec['id']]
        out['saved'] = {'fieldBoss': boss, 'record': rec is not None, 'restoredRecord': back is not None}
        if boss is None and spec.get('manualRechallenge') is not True: problems.append('slot not saved')
        if rec is None or back is None: problems.append('record not kept through save/restore')
    out['problems'] = problems
    report[node] = out
    print(node, 'ok' if not problems else problems, 'moves', out['moves'], 'phase', out['phase'], flush=True)
    if problems: failed.append(node)
dest = ROOT / 'evidence' / stage
dest.mkdir(parents=True, exist_ok=True)
(dest / f'legend-fight-{group}.json').write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str) + '\n', encoding='utf8')
print(f'{len(rows)-len(failed)}/{len(rows)} legends reached, fought, won, recorded and saved')
assert not failed, failed
