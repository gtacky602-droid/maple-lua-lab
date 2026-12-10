"""Compare chapter-boss draws against the packed screen cache, including warmed entries."""
import argparse,gzip,json,time
from pathlib import Path
from audit_packed_roar import load_engine,ROOT
from runtime import native

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('base','overlay','save','output'):p.add_argument(k,type=Path)
    p.add_argument('--watchtower',action='store_true');p.add_argument('--memory',action='store_true');p.add_argument('--benchmark',action='store_true');p.add_argument('--natural',type=int,default=0);p.add_argument('--ticks',type=int,default=1100);p.add_argument('--projection',action='store_true')
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    vm,ctx=load_engine(a.base,a.overlay)
    view_path=a.overlay/'MapleView.lua'
    view=(view_path if view_path.is_file() else a.base/'MapleView.lua').read_text(encoding='utf8')
    prefix=view.split('local workshop,workshopIndex=nil,1')[0]
    anchor='local function raster(f,width,height)'
    assert prefix.count(anchor)==1
    prefix=prefix.replace(anchor,"""ctx.clearQuarryAuditCache=function()for k in pairs(quarrySlots) do quarrySlots[k]=nil end end;ctx.quarryCacheCost=function(width)
      local slot=quarrySlots[width]
      if not slot or not slot.rows then return 0,0 end
      local pixels=0;for _,row in ipairs(slot.rows)do pixels=pixels+#row end
      return #slot.rows,pixels
    end
    """+anchor)
    painter=(ROOT/'tools/verify_azhdaha_native_painter.lua').read_text(encoding='utf8')
    vm.globals().Color=vm.eval('{FromRGB=function()return 1 end,FromRGBA=function()return 1 end}')
    vm.execute(prefix+painter+'ctx.fit=fitForeground;ctx.raster=raster;ctx.getFitState=function()return lastWidth,lastBudget,probeIn end;ctx.setFitState=function(w,b,p)lastWidth,lastBudget,probeIn=w,b,p end;ctx.bind=function(st)s=st end\nend')(ctx)
    fixture=vm.execute((ROOT/'tools/watchtower_cache_fixture.lua').read_bytes()) if a.watchtower else None
    test,challenge,speed,screenshot,natural=vm.execute((ROOT/'tools/audit_quarry_body.lua').read_bytes())(ctx,vm.table_from(json.loads(a.save.read_bytes()),recursive=True),fixture)
    poses=['idle','dormant','wake','windup','strike','stagger']
    if a.watchtower:poses=['idleFresh','idleWorn','brace','raise','swingFresh','swingWorn','staggerFresh','staggerWorn']
    costs={};records=[];start=time.perf_counter()
    for t in range(a.ticks):
        idx=(t//8)%(2*len(poses));pose=poses[idx%len(poses)];dir=-1 if idx<len(poses) else 1
        shift=[0,0,0,0,.25,.25,.25,.5][t%8]
        row=native(test(pose,dir,shift,t));records.append([t,pose,dir,shift,*row])
        count,visible=ctx.quarryCacheCost(row[4]);entry=costs.setdefault(pose,[])
        if count:entry.append((count,visible))
    n=0
    if a.projection:
        for pose in poses:
            for direction in (-1,1):
                for width in [128,176,320,480,640]:
                    for x in [-160,-34.5,319.75,320,320.125,904.5,960]:
                        challenge(pose,direction,x,width);n+=1
    if a.memory:
        stats=[]
        for pose in poses:
            ctx.clearQuarryAuditCache()
            widths=range(48,641,16)
            for w in widths:challenge(pose,1,320.125,w)
            rows,pix=zip(*(ctx.quarryCacheCost(w) for w in widths))
            assert not any(rows[:-1]) and 0<rows[-1]<1200
            assert not any(pix[:-1]) and pix[-1]>0
            collect=vm.eval("function()collectgarbage('collect');return collectgarbage('count') end")
            full=collect();ctx.clearQuarryAuditCache();empty=collect()
            stats.append({'pose':pose,'widths':len(widths),'peakAllWidthsRetainedKiB':round(full-empty,2),'oneWidth640RowCopies':rows[-1],'oneWidth640OpaquePixels':pix[-1]})
        (a.output/'cache-memory.json').write_text(json.dumps(stats,indent=2)+'\n',encoding='utf8')
    if a.benchmark:
        import statistics
        from test_weekly_composed_tiles import pixels
        from PIL import Image,ImageDraw
        board=Image.new('RGB',(720,((len(poses)+1)//2)*225),'#21242a')
        for i,pose in enumerate(poses):
            draws,w=screenshot(pose)
            img=pixels(draws,w).resize((360,202),Image.Resampling.NEAREST)
            left,top=(i%2)*360,(i//2)*225;board.paste(img,(left,top+21))
            ImageDraw.Draw(board).text((left+3,top+3),pose,fill='white')
        board.save(a.output/('watchtower-poses.png' if a.watchtower else 'six-poses.png'))
        perf={}
        for pattern in ('stationary','moving'):
            buckets={False:[],True:[]};counts={}
            for rep in range(3):
                for enabled in ((False,True) if rep%2==0 else (True,False)):
                    times,count=speed(enabled,pattern,96)
                    buckets[enabled].extend(times.values());counts[enabled]=count
            assert counts[False]==counts[True]
            perf[pattern]={('cache' if k else 'original'):{'trials':len(v),'medianMs':round(statistics.median(v),4),'meanMs':round(statistics.mean(v),4),'p95Ms':round(sorted(v)[int(.95*len(v))],4)} for k,v in buckets.items()}
        (a.output/'performance.json').write_text(json.dumps(perf,indent=2)+'\n',encoding='utf8')
    if a.natural:
        # Reload this fixture after pose setup and the timing sweep.
        fresh=vm.execute((ROOT/'tools/audit_quarry_body.lua').read_bytes())(ctx,vm.table_from(json.loads(a.save.read_bytes()),recursive=True),fixture)[-1]
        log=[native(fresh(t)) for t in range(1,a.natural+1)]
        from collections import Counter
        stats={'frames':len(log),'poses':dict(Counter(r[1] for r in log)),'widths':sorted(set(r[5] for r in log)),'peakForeground':max(r[6] for r in log),'uiWrites':sum(r[7] for r in log),'first':log[0],'last':log[-1]}
        (a.output/'natural-summary.json').write_text(json.dumps(stats,indent=2)+'\n',encoding='utf8')
        (a.output/'natural.json.gz').write_bytes(gzip.compress(json.dumps(log).encode(),mtime=0))
    per={k:{'frames':len(rs),'bodyRectangles':rs[0][4],'minimumWidth':min(r[8] for r in rs),'maxFitted':max(r[7] for r in rs),'uiWrites':sum(r[9] for r in rs)} for k in poses if (rs:=[r for r in records if r[1]==k])}
    summary={'frames':len(records),'poses':per,'warmRowCopies':{k:[min(r[0] for r in v),max(r[0] for r in v)] for k,v in costs.items() if v},'projectionCases':n,'projectionComparisons':n*3,'cpuWallSeconds':round(time.perf_counter()-start,3),'pixelRunDiffs':0,'uiWriteDiffs':0}
    (a.output/'comparison.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    (a.output/'frames.json.gz').write_bytes(gzip.compress(json.dumps(records,separators=(',',':')).encode(),mtime=0))
    print(summary)
if __name__=='__main__':main()
