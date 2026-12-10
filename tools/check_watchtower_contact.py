"""Compare real enemy damage, normal-attack reach and continuous quest progress on both packed stages."""
import argparse,gzip,json
from pathlib import Path
from audit_packed_roar import load_engine
from runtime import native

FIGHT="""function(C,recipe)
 local function start()
  local s=C.restore(recipe.checkpoint,12);C.enterStoryNode(s,recipe.atNode)
  for _,e in ipairs(s.enemies) do if e.spawnId=='mond-watchtower-1' then return s,e,s.actors[s.active] end end
  error('missing watchtower boss')
 end
 local function probe(x,y,side,worn)
  local s,e,a=start()
  a.x,a.y,a.dir=e.x+side*x,e.y+y,-side
  if worn then e.hp=math.floor(e.maxhp*.4) end
  s.actors[2].hp=0;s.holdAllyFire=true
  local hp=e.hp
  assert(C.attack(s,a,'normal'))
  for t=1,24 do C.step(s,1/60,{}) end
  return {x,y,side,worn,hp,e.hp,a.hp,C.enemyHeadY(e),C.canTargetEnemy(e)}
 end
 local function journey()
  local s,e,a=start();local log={}
  local quest=s.story.quests['mond-watchtower-clear']
  assert(quest and e.maxhp==45)
  for t=1,1100 do
   local q=s.story.quests['mond-watchtower-clear']
   local target
   for _,n in ipairs(s.enemies) do if n.hp>0 and C.canTargetEnemy(n) and (not target or math.abs(n.x-a.x)<math.abs(target.x-a.x)) then target=n end end
   local dx=target and target.x-a.x or 0
   local left,right=target and dx< -65,target and dx>65
   if target and not left and not right and dx*a.dir<0 then left=dx<0;right=dx>0 end
   C.step(s,1/60,{left=left,right=right,attack=target and math.abs(dx)<110})
   log[t]={t,a.hp,e.hp,e.x,e.y,a.x,a.y,q.count,q.status}
  end
  return log
 end
 return probe,journey
end"""
def run(base,recipe):
    vm,ctx=load_engine(base,base)
    probe,journey=vm.eval(FIGHT)(ctx.C,vm.table_from(recipe,recursive=True))
    contacts=[native(probe(x,y,side,worn)) for x in [18,48,72,90,110,150] for y in [0,-32,-95] for side in [-1,1] for worn in [False,True]]
    return contacts,native(journey())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['old','new','checkpoint','out']:p.add_argument(k,type=Path)
    a=p.parse_args();recipe=json.loads(a.checkpoint.read_bytes())
    old=run(a.old,recipe);new=run(a.new,recipe)
    assert old==new
    contacts,journey=new
    assert any(x[5]<x[4] for x in contacts) and any(x[5]==x[4] for x in contacts)
    assert any(x[2]<=0 for x in journey) and journey[-1][7]>journey[0][7]
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/'normal-contacts.json').write_text(json.dumps(contacts,separators=(',',':'))+'\n',encoding='utf8')
    (a.out/'normal-fight.json.gz').write_bytes(gzip.compress(json.dumps(journey,separators=(',',':')).encode(),mtime=0))
    print('contacts',len(contacts),'hits',sum(x[5]<x[4] for x in contacts),'ticks',len(journey),'first/last',journey[0],journey[-1])
if __name__=='__main__':main()
