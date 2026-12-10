"""Compare every projectile tick, command count and actual Lua HP on the same fixed routes."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from audit_boss_reaction_routes import C,L,ROOT
from runtime import native

PROBE="""function(C,moves,controller,spec,key,facing,position,packed)
 local function up(f,name)
  for i=1,100 do local k,v=debug.getupvalue(f,i);if k==name then return v end end
  error(name)
 end
 local s=C.new(12)
 C.action(s,'story_start')
 C.enterStoryNode(s,'sumeru-hub')
 C.enterStoryNode(s,'sumeru-heretic-lattice')
 local w=C.currentWeeklyBoss(s)
 local a=s.actors[1]
 a.x,a.y,a.ground,a.hp,a.maxhp,a.inv=position,480,true,10000,10000,0
 s.actors[2].hp=0
 w.primary.x=facing==1 and 274 or 686
 local c=up(up(controller.finish,packed and 'ac' or 'tick'),packed and 'Y' or 'start')(s,w,spec,key)
 local draw=up(controller.observe,packed and 'aj' or 'hazards')
 local hp,commands,shots,timeline={},{},{},{}
 for t=0,c.move.total-1 do
  c.t=t
  if t>0 then
   s.t=s.t+1/60;a.inv=math.max(0,a.inv-1/60)
   moves.tick(s,w,spec,c)
  end
  local f={draws={}}
  draw(f,s,spec,c)
  hp[#hp+1]=a.hp
  commands[#commands+1]=#f.draws
  local row={}
  for _,p in ipairs(c.shots) do row[#row+1]=string.format('%.8f,%.8f',p.x,p.y) end
  shots[#shots+1]=table.concat(row,'|')
  if #hp>1 and hp[#hp]~=hp[#hp-1] then timeline[#timeline+1]={t,hp[#hp-1]-hp[#hp]} end
 end
 return hp,commands,shots,timeline
end"""

def modules(revision):
    def source(name):
        return ((ROOT/name).read_bytes() if revision is None else
                subprocess.check_output(['git','show',revision+':'+name],cwd=ROOT))
    moves=L.execute(source('weekly-heretic-attacks.lua'))(C)
    return moves,L.execute(source('weekly-heretic.lua'))(C,moves)

def digest(data):
    return hashlib.sha256(json.dumps(data,separators=(',',':')).encode()).hexdigest()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--before',default='68dee70e')
    p.add_argument('--packed',type=Path,help='Full source stage readback')
    p.add_argument('--overlay',type=Path,help='Patched module directory or full candidate readback')
    p.add_argument('--out',type=Path,default=ROOT/'evidence/boss-geometry/heretic-projectile-comparison.json')
    args=p.parse_args()
    weekly=json.loads((ROOT/'content/weekly-boss-spawns.json').read_bytes())['weeklyBosses']
    spec=L.table_from(next(b for b in weekly if b['controller']=='heretic'),recursive=True)
    if args.packed:
        from audit_packed_roar import load_engine
        if not args.overlay:p.error('--packed requires --overlay')
        engines=[]
        for candidate in (args.packed,args.overlay):
            engine,ctx=load_engine(args.packed,candidate)
            moves=ctx.modules['weekly-heretic-attacks']()(ctx.C)
            boss=ctx.modules['weekly-heretic']()(ctx.C,moves)
            packed_spec=next(v for v in ctx.refs[547].values() if v.controller=='heretic')
            engines.append((engine.eval(PROBE),ctx.C,moves,boss,packed_spec,True))
    else:
        engines=[(L.eval(PROBE),C,*modules(rev),spec,False) for rev in (args.before,None)]
    records=[]
    for move in ('WH02','WH03','WH09','WH15','WH16'):
        for side in (-1,1):
            for pos in (90,215,330,480,655,745,880):
                traces=[]
                for probe,core,moves,boss,setup,is_packed in engines:
                    raw=probe(core,moves,boss,setup,move,side,pos,is_packed)
                    traces.append([native(v) for v in raw])
                assert traces[0]==traces[1],(move,side,pos)
                hp,draws,shots,hits=traces[1]
                records.append(dict(move=move,facing=side,x=pos,frames=len(hp),hits=hits,
                                    hp_hash=digest(hp),projectile_path_hash=digest(shots),draw_calls_hash=digest(draws)))
    assert all(any(r['hits'] for r in records if r['move']==k) for k in spec.moves if k in ('WH02','WH03','WH09','WH15','WH16'))
    baseline=str(args.packed) if args.packed else args.before
    args.out.write_text(json.dumps(dict(baseline=baseline,cases=records),indent=2)+'\n',encoding='utf8')
    print(len(records),'cases with identical HP, hits, paths and draw-call counts')
