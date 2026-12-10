"""Run isolated real Chrome P2 /api/frame trials on the wolf. Only pre-fight HP may vary."""
import argparse
from contextlib import nullcontext
import p2_wolf_r517_cue as spin
import gzip
import hashlib
import json
import threading
from pathlib import Path
from copy import deepcopy
import measure_p2_boss_web as bench
import p2_web_trial
import server

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence/p2-wolf-human-policy'
DRIVER=Path(__file__).with_name('p2_wolf_human_policy.js')
def cue(result):
    w=result.get('weeklyBoss') or {}
    a=next((a for a in result.get('actors',[]) if a['hp']>0),None)
    if not a:return None
    draws=result.get('draws',[])
    dots=[d for d in draws if d.get('kind')=='rect' and d.get('h')==3 and 0<d.get('w',0)<=9 and d.get('color') in ('#74ddff','#b9f4d9','#b9f4d966','#ffd2a0')]
    move=w.get('move')
    ys={'WA01':476,'WA02':476,'WA03':476,'WA04':476,'WA05':476,'WA06':476,'WA07':478,'WA08':452,'WA10':390,'WA11':476}
    points=[]
    if move=='WA09':
        for y in (352.8,476):
            xs=[d['x'] for d in dots if d['color']=='#74ddff' and abs(d['y']-y)<1]
            if len(xs)==12:points=[xs[i]+25 for i in (0,4,8)];break
        if not points:return None
    elif move not in ys or not any(abs(d['y']-ys[move])<1 for d in dots):return None
    blades=[d for d in draws if d.get('kind')=='rect' and d.get('w')==12 and d.get('h')==48 and abs(d['x']+6-a['x'])<=100]
    return dict(kind=move+'-floor',points=points,lowNear=any(d['y']==428 for d in blades),highNear=any(d['y']==331 for d in blades))

class Display(bench.Quiet):
    def send_json(self,status,result,ranking_cookie=None,*,frame=False):
        if frame and result.get('weeklyBoss'):
            visible=cue(result)
            if getattr(self.server,'wolf_spin_display',None):
                rim=spin.mark(result)
                if rim:visible=rim
                elif visible and visible['kind']=='WA05-floor':
                    tiles=[d for d in result['draws'] if d.get('color')=='#74ddff' and d.get('h')==3 and d.get('w')<=9 and d.get('y')==476]
                    visible=dict(visible,shade='#74ddff',bounds=[min(d['x'] for d in tiles),max(d['x']+d['w'] for d in tiles)]) if len(tiles)>=10 else None
            result['weeklyBoss']['visible']=visible
        super().send_json(status,result,ranking_cookie,frame=frame)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--spin-display',choices=('baseline','r517'),help='Measure the first actual old/new WA05 drawing in a separate diagnostic series')
    p.add_argument('--verify-projection',action='store_true',help='Store a matching-seed replay separately for comparison with the original full-frame conversion')
    p.add_argument('--route',choices=('return','retained'),default='return')
    p.add_argument('--hp',type=int,default=145700)
    p.add_argument('--indices',nargs='+',type=int,required=True)
    p.add_argument('--style',choices=['regular','expert'],required=True)
    p.add_argument('--reaction',type=int,choices=[15,24],required=True)
    p.add_argument('--lag',type=int,choices=[0,15,30],required=True)
    p.add_argument('--cap',type=int,default=600)
    args=p.parse_args()
    driver=DRIVER.read_text(encoding='utf8')
    if args.route=='retained':
        extra=DRIVER.with_name('p2_wolf_retained_cover.js').read_text(encoding='utf8')
        driver=driver.replace(' const decide='," const retained=("+extra+")({reaction,lag});\n const decide=")
        anchor='  if(a.id===1 && Math.abs'
        assert driver.count(anchor)==1
        branch="""  const shelter=retained(obs,f,tick);
  if(shelter.active){keys=shelter.keys;acts=shelter.acts;}
"""
        driver=driver.replace(anchor,branch+anchor)
    if args.spin_display:driver=spin.instrument(driver)
    original=p2_web_trial.read_proposals
    def sample(root):
        rows=deepcopy(original(root))
        assert rows['weekly']['id']=='boss-29020101' and rows['weekly']['P2']['hp']==145700
        rows['weekly']['P2']['hp']=args.hp
        return rows
    p2_web_trial.read_proposals=sample
    # Filter after the game produced the complete draw list, before converting it
    # to Python. The browser uses only the fields retained by the test handler.
    raw_native=server.native
    def project(f):
        if hasattr(f,'items') and f.draws is not None and f.actors is not None:
            env=next((e for e in bench.SESSIONS.values() if 'wolfProjection' in e),None)
            if env is not None:
                f=env['wolfProjection'](f)
        return raw_native(f)
    server.native=project
    case=deepcopy(bench.CASES['andrius'])
    case['expected']['p2'][-1]=args.hp
    entry=next(e for e in bench.roster() if e['bossId']==case['boss'])
    art=spin.TemporaryArt(ROOT,OUT/'spin-display') if args.spin_display=='r517' else nullcontext()
    with art,bench.LabServer(('127.0.0.1',0),Display,daily_path=':memory:',ranking_path=':memory:',p2_trial=True) as host,bench.sync_playwright() as pw:
        host.wolf_spin_display=args.spin_display
        threading.Thread(target=host.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
        page=browser.new_page()
        page.route('**/__probe__',lambda r:r.fulfill(status=200,body='<title>wolf</title>',content_type='text/html'))
        page.goto(f'http://127.0.0.1:{host.server_port}/__probe__')
        for index in args.indices:
            key=f'{args.hp}-{args.style}-r{args.reaction}-l{args.lag}-s{index}'
            if args.route!='return':key+='-'+args.route
            dest=OUT/('projection-parity' if args.verify_projection else 'trials')/(key+'.json.gz')
            if args.spin_display:dest=OUT/'spin-display'/args.spin_display/(key+'.json.gz')
            if dest.exists():continue
            sid=page.evaluate("""async()=>(await(await fetch('/api/frame',{method:'POST',body:JSON.stringify({steps:0})})).json()).session""")
            seed=1+int.from_bytes(hashlib.sha256(f'maple-boss-benchmark:{7244183+index}'.encode()).digest()[:8],'big')%2147483646
            with bench.LOCK:
                setup=bench.prepare(sid,case,entry,'p2',seed)
                env=bench.SESSIONS[sid]
                env['wolfProjection']=env['lua'].eval("""function(f)
                  local marks={}
                  for _,d in ipairs(f.draws) do
                   if d.kind=='rect' and (d.h==3 and d.w<=9 or d.w==12 and d.h==48 or (d.color=='#85e5ff' or d.color=='#ffe5bf') and (d.h==2 or d.w==2)) then marks[#marks+1]=d end
                  end
                  return {t=f.t,events=f.events,actors=f.actors,weeklyBoss=f.weeklyBoss,
                    story={node=f.story.node},progression={level=f.progression.level},returns=f.returns,
                    draws=marks,commands=f.commands or 0}
                end""")
            row=page.evaluate(driver,dict(sid=sid,seed=seed,style=args.style,reaction=args.reaction,lag=args.lag,cap=args.cap))
            row.update(index=index,route=args.route,setup=setup,game=bench.BUILD,policySha256=hashlib.sha256(driver.encode()).hexdigest())
            if args.spin_display:row['spinDisplay']=args.spin_display
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(gzip.compress(json.dumps(row,ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
            print(key,row['end'],row['tick']/60,row['bossHP'],row['cause'],flush=True)
            with bench.LOCK:bench.SESSIONS.pop(sid,None)
        browser.close();host.shutdown()
if __name__=='__main__':main()
