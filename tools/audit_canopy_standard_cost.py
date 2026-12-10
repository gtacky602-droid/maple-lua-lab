"""Run a shared combat checkpoint in the named standard, counting its issued UI writes."""
import argparse,gzip,hashlib,json,re
from pathlib import Path
from audit_packed_roar import load_engine
from runtime import ROOT,native

SIM="""function(ctx,item,limit)
 local C=ctx.C
 local s=C.restore(item.checkpoint,8)
 assert(C.setContentLevelCap(s,80))
 C.enterStoryNode(s,item.node)
 s.actors[1].x,s.actors[1].y=item.x,item.y
 s.actors[2].x,s.actors[2].y=item.x-55,item.y
 for _=1,2 do C.step(s,1/60,{}) end
 s.holdAllyFire=true
 if item.id=='Canopy' then s.actors[1].x,s.actors[2].x=812,732 end
 if item.approach then
  assert(s.enemies[1]);s.actors[1].x=s.enemies[1].x-20
 end
 ctx.bindState(s)
 local poseNames={}
 for pose,art in pairs(item.id=='Canopy' and C.canopySheetArt or C.lanternSheetArt) do poseNames[art]=pose end
 local draw=C.drawFieldDisplayArt
 local mode,profile,pose,body
 C.drawFieldDisplayArt=function(frame,art,x,y,h,m,p,...)
  if not poseNames[art] then return draw(frame,art,x,y,h,m,p,...) end
  local n=#frame.draws
  local v=draw(frame,art,x,y,h,m,p,...)
  mode,profile,pose,body=m,p,(pose and pose..'+' or '')..poseNames[art],(body or 0)+#frame.draws-n
  return v
 end
 local paint=ctx.makePainter()
 local out={}
 for tick=0,limit-1 do
  body,pose=nil,nil
  local f=C.frame(s,'sprite','h64c32')
  if item.id=='Canopy' then assert(body and f.fieldBoss.chapterBossPose==pose) end
  if body then assert(mode=='rect' and profile=='h48c32') end
  body,pose=body or 0,pose or 'offscreen'
  local runs,width=ctx.fit(f,5504)
  local writes=paint(runs)
  out[#out+1]={tick,pose,body,#runs,width,writes,f.fieldBoss and f.fieldBoss.hp or -1,s.actors[1].hp,s.actors[2].hp,s.camera}
  C.step(s,1/60,{})
 end
 return out
end"""

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('base',type=Path);p.add_argument('fixture',type=Path)
    p.add_argument('out',type=Path);p.add_argument('--overlay',type=Path);p.add_argument('--ticks',type=int,default=1100)
    p.add_argument('--case',choices=['Canopy','LanternShell','LanternFinal','LanternClose'],default='Canopy')
    args=p.parse_args()
    lua,ctx=load_engine(args.base,args.overlay or args.base)
    raw=(args.base/'MapleView.lua').read_text(encoding='utf8')
    anchor='local workshop,workshopIndex=nil,1'
    assert raw.count(anchor)==1
    assert "frame=C.frame(s,'sprite','h64c32')" in raw
    mock=(ROOT/'tools/verify_azhdaha_native_painter.lua').read_text(encoding='utf8')
    lua.globals().Color=lua.eval('{FromRGB=function()return 1 end,FromRGBA=function()return 1 end}')
    lua.execute(raw.split(anchor)[0]+mock+'ctx.fit=fitForeground;ctx.bindState=function(st)s=st end\nend')(ctx)
    q=next(v for v in args.fixture.read_text(encoding='utf8').splitlines() if v.startswith('local rectAuditCases='))
    item=next(item for item in lua.execute('return '+q.split('=',1)[1]).values() if item.id==('LanternShell' if args.case=='LanternClose' else args.case))
    item.approach=args.case=='LanternClose'
    rows=native(lua.eval(SIM)(ctx,item,args.ticks))
    payload=json.dumps(rows,separators=(',',':')).encode()
    args.out.mkdir(parents=True,exist_ok=True)
    with gzip.GzipFile(args.out/'frames.json.gz',mode='wb',mtime=0) as gz:gz.write(payload)
    by_pose={}
    for t,pose,n,count,width,writes,*_ in rows:
        a=by_pose.setdefault(pose,dict(frames=0,body=n,peakForeground=0,writes=0,minWidth=640))
        assert a['body']==n
        a['frames']+=1;a['peakForeground']=max(a['peakForeground'],count)
        a['writes']+=writes;a['minWidth']=min(a['minWidth'],width)
    sem=hashlib.sha256(json.dumps([[r[0],r[1]]+r[6:] for r in rows],separators=(',',':')).encode()).hexdigest()
    summary=dict(stage=args.base.parents[1].name,mode='rect',profile='h48c32',poses=by_pose,frameCount=len(rows),
      totalWrites=sum(r[5] for r in rows),peakWrites=max(r[5] for r in rows),
      peakForeground=max(r[3] for r in rows),semanticSha256=sem)
    (args.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    print(summary,flush=True)

if __name__=='__main__':main()
