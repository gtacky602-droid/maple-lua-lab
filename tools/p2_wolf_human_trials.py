"""Run isolated real Chrome P2 /api/frame trials on the wolf. Only pre-fight HP may vary."""
import argparse
from contextlib import nullcontext
import p2_wolf_r517_cue as spin
import p2_wolf_r518_cue as dash
import p2_wolf_blade_probe as blade
import p2_wolf_r521_swipe as swipe
import p2_wolf_landing as landing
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
            if getattr(self.server,'blade_plan',None) and result['weeklyBoss'].get('move')=='WA08':
                result['weeklyBoss']['blade']=blade.observe(result)
            visible=cue(result)
            if getattr(self.server,'wolf_spin_display',None):
                rim=spin.mark(result) or (dash.mark(result) if getattr(self.server,'wolf_dash_display',None) else None)
                if rim:visible=rim
                elif visible and (visible['kind']=='WA05-floor' or getattr(self.server,'wolf_dash_display',None) and visible['kind']=='WA04-floor'):
                    tiles=[d for d in result['draws'] if d.get('color')=='#74ddff' and d.get('h')==3 and d.get('w')<=9 and d.get('y')==476]
                    minimum=1 if visible['kind']=='WA04-floor' and self.server.wolf_dash_display!='r517-filter10' else 10
                    visible=dict(visible,shade='#74ddff',bounds=[min(d['x'] for d in tiles),max(d['x']+d['w'] for d in tiles)]) if len(tiles)>=minimum else None
            swipe_option=getattr(self.server,'swipe_display',None)
            if swipe_option and result['weeklyBoss'].get('move')=='WA01':
                if swipe_option=='r521':
                    visible=swipe.mark(result)
                elif visible and visible['kind']=='WA01-floor':
                    floor=[d for d in result['draws'] if d.get('color')=='#74ddff' and d.get('h')==3 and d['w']<=9 and d['y']==476]
                    assert floor
                    visible=dict(visible,shade='#74ddff',bounds=[min(d['x'] for d in floor),max(d['x']+d['w'] for d in floor)])
            if getattr(self.server,'leap_plan',None) and result['weeklyBoss'].get('move')=='WA03' and visible:
                glyph=landing.mark(result)
                if glyph:visible=dict(visible,**glyph)
            result['weeklyBoss']['visible']=visible
        super().send_json(status,result,ranking_cookie,frame=frame)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--leap-plan',choices=('observe',))
    p.add_argument('--swipe-display',choices=('r518','r521'))
    p.add_argument("--blade-snaps",action="store_true")
    p.add_argument('--blade-lock',type=int,choices=(26,60),default=60)
    p.add_argument('--blade-plan',choices=('observe','retreat','oneway','cuejump','capture'))
    p.add_argument('--dash-display',choices=('r517','shape42','r518','r518-walk','r517-filter10'),help='Compare the earlier line and the drawn swept capsule at frozen/standard lock')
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
    if args.blade_lock!=60 and not args.blade_plan:p.error("--blade-lock requires --blade-plan")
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
    if args.spin_display or args.dash_display:driver=spin.instrument(driver)
    if args.dash_display=='r518-walk':driver=dash.walk_policy(driver)
    if args.blade_plan:
        assert args.dash_display=="r518"
        driver=blade.instrument(driver,args.blade_plan)
    policy_before_guard=hashlib.sha256(driver.encode()).hexdigest()
    if args.blade_lock==26 or args.blade_plan=='cuejump':
        driver=blade.terminal_guard(driver)
    if args.swipe_display:
        assert args.blade_plan in ('oneway','cuejump') and args.blade_lock==26 and args.dash_display=='r518'
        driver=swipe.instrument(driver)
        if args.blade_plan=="cuejump":driver=swipe.combined(driver)
    if args.leap_plan:
        assert args.swipe_display=="r521" and args.blade_plan=="cuejump"
        landing.source_receipt()
        driver=landing.instrument(driver,args.leap_plan)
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
                if args.leap_plan and env.get('landingCapture') and f.weeklyBoss and f.weeklyBoss.move=='WA03' and f.weeklyBoss.tick in (48,102,105,108):
                    prefix='final' if f.t>50 else 'first'
                    tag=args.leap_plan+'-'+prefix+'-'+str(f.weeklyBoss.tick)
                    if tag not in env['wolfCaptured']:
                        blade.save_frame(raw_native(f),tag,landing.OUT/'captures');env['wolfCaptured'].add(tag)
                if args.blade_snaps and args.swipe_display and args.blade_plan=='cuejump' and env.get('combinedCapture'):
                    event=None
                    if f.weeklyBoss:
                        if f.weeklyBoss.move=='WA01' and f.weeklyBoss.tick==3:event='claw'
                        if f.weeklyBoss.move=='WA08' and f.weeklyBoss.tick==96:event='jump'
                        if f.weeklyBoss.hp==0:event='kill'
                    if event is None and 'kill' not in env['wolfCaptured'] and f.events:
                        recent=f.events[len(f.events)]
                        if recent and recent.kind=='kill' and recent.target==29020101:event='kill'
                    if event and event not in env['wolfCaptured']:
                        blade.save_frame(raw_native(f),event,OUT/'combined-r521/captures')
                        env['wolfCaptured'].add(event)
                if args.swipe_display and env.get('wolfCapture') and f.weeklyBoss and f.weeklyBoss.move=='WA01' and f.weeklyBoss.tick in (3,36,60):
                    tag=args.swipe_display+'-'+str(f.weeklyBoss.tick)
                    if tag not in env['wolfCaptured']:
                        blade.save_frame(raw_native(f),tag,swipe.OUT/'captures')
                        env['wolfCaptured'].add(tag)
                if args.blade_lock==26 and args.blade_plan in ('observe','cuejump') and env.get('wolfCapture') and f.weeklyBoss and f.weeklyBoss.move=='WA08' and f.weeklyBoss.tick in (27,69,96):
                    tag=args.blade_plan+'-'+str(f.weeklyBoss.tick)
                    if tag not in env['wolfCaptured']:
                        blade.save_frame(raw_native(f),tag,OUT/'blade-lock26/captures')
                        env['wolfCaptured'].add(tag)
                if args.blade_lock==60 and args.blade_plan in ('observe','capture') and env.get('wolfCapture') and f.weeklyBoss and f.weeklyBoss.move=='WA08' and f.weeklyBoss.tick in (60,102,195,282):
                    tag='WA08-'+str(f.weeklyBoss.tick)
                    if tag not in env['wolfCaptured']:
                        blade.save_frame(raw_native(f),tag)
                        env['wolfCaptured'].add(tag)
                if args.blade_plan=='capture' and env.get('wolfCapture') and len(env['bladeLog'])>env.get('savedBladeHits',0):
                    hit=env['bladeLog'][len(env['bladeLog'])]
                    blade.save_frame(raw_native(f),'hit-'+str(hit.cast))
                    env['savedBladeHits']=len(env['bladeLog'])
                f=env['wolfProjection'](f)
        return raw_native(f)
    server.native=project
    case=deepcopy(bench.CASES['andrius'])
    case['expected']['p2'][-1]=args.hp
    entry=next(e for e in bench.roster() if e['bossId']==case['boss'])
    art=spin.TemporaryArt(ROOT,OUT/'spin-display') if args.spin_display=='r517' else nullcontext()
    if args.dash_display:
        art=spin.TemporaryArt(ROOT,OUT/'dash-display'/'r517-source') if args.dash_display in ('r517','r517-filter10') else spin.TemporaryArt(ROOT,OUT/'dash-display',dash.overlay)
    if args.swipe_display:
        art=spin.TemporaryArt(ROOT,swipe.OUT/('source-'+args.swipe_display),swipe.overlay if args.swipe_display=='r521' else dash.overlay)
    with art,bench.LabServer(('127.0.0.1',0),Display,daily_path=':memory:',ranking_path=':memory:',p2_trial=True) as host,bench.sync_playwright() as pw:
        host.wolf_spin_display=args.spin_display or args.dash_display
        host.wolf_dash_display=args.dash_display
        host.blade_plan=args.blade_plan
        host.swipe_display=args.swipe_display
        host.leap_plan=args.leap_plan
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
            if args.dash_display:dest=OUT/'dash-display'/{'r517':'r517-control','r517-filter10':'r517'}.get(args.dash_display,args.dash_display)/(key+'.json.gz')
            if args.blade_plan:dest=blade.OUT/args.blade_plan/(key+'.json.gz')
            if args.blade_lock==26 or args.blade_plan=='cuejump':
                group='cuejump60' if args.blade_lock==60 else args.blade_plan
                dest=OUT/'blade-lock26'/group/(key+'.json.gz')
            if args.swipe_display:dest=swipe.OUT/args.swipe_display/(key+'.json.gz')
            if args.swipe_display and args.blade_plan=='cuejump':
                cohort='development' if index in (1851,1852) else 'holdout'
                dest=OUT/'combined-r521'/cohort/(key+'.json.gz')
            if args.blade_snaps:
                assert args.blade_lock==26 and (args.blade_plan=='cuejump' or args.swipe_display)
                folder=swipe.OUT/('capture-'+args.swipe_display) if args.swipe_display else OUT/'blade-lock26/capture-replay'
                if args.swipe_display and args.blade_plan=='cuejump':folder=OUT/'combined-r521/capture-replay'
                dest=folder/(key+'.json.gz')
            if args.leap_plan:dest=landing.OUT/args.leap_plan/(key+'.json.gz')
            if dest.exists():continue
            sid=page.evaluate("""async()=>(await(await fetch('/api/frame',{method:'POST',body:JSON.stringify({steps:0})})).json()).session""")
            seed=1+int.from_bytes(hashlib.sha256(f'maple-boss-benchmark:{7244183+index}'.encode()).digest()[:8],'big')%2147483646
            with bench.LOCK:
                setup=bench.prepare(sid,case,entry,'p2',seed)
                env=bench.SESSIONS[sid]
                if args.dash_display:
                    _,spec=env['core'].currentWeeklyBoss(env['state'])
                    assert spec.moves.WA04.lock==42 and spec.moves.WA04.damage==25
                    if args.dash_display in ('r518','r518-walk'):spec.moves.WA04.lock=24
                if args.blade_plan:
                    if args.swipe_display:assert spec.moves.WA01.lock==36
                    move=spec.moves.WA08
                    assert (move.lock,move.total,move.damage)==(60,408,18)
                    move.lock=args.blade_lock
                    blade_log=blade.attach(env)
                    env['bladeLog']=blade_log
                    env['wolfCapture']=(args.hp,index)==(90100,1851)
                    env['wolfCaptured']=set()
                    if args.leap_plan:
                        leap_log=landing.attach(env)
                        env['landingCapture']=(args.hp,index)==(90100,936501)
                    env['combinedCapture']=(args.hp,index)==(90100,1852)
                env['wolfProjection']=env['lua'].eval("""function(f)
                  local marks={}
                  for _,d in ipairs(f.draws) do
                   if d.kind=='rect' and (d.h==3 and d.w<=9 or d.w==12 and d.h==48 or d.color=='#a0e9fb' or d.color=='#ffdfa1' or d.color=='#aff2ff' or d.color=='#ffe0ad' or (d.color=='#85e5ff' or d.color=='#ffe5bf') and (d.h==2 or d.w==2)) then marks[#marks+1]=d end
                  end
                  return {t=f.t,active=f.active,events=f.events,actors=f.actors,weeklyBoss=f.weeklyBoss,
                    story={node=f.story.node},progression={level=f.progression.level},returns=f.returns,
                    draws=marks,commands=f.commands or 0}
                end""")
            row=page.evaluate(driver,dict(sid=sid,seed=seed,style=args.style,reaction=args.reaction,lag=args.lag,cap=args.cap))
            row.update(index=index,route=args.route,setup=setup,game=bench.BUILD,policySha256=hashlib.sha256(driver.encode()).hexdigest())
            if args.leap_plan:row.update(leapPlan=args.leap_plan,leapContacts=raw_native(leap_log))
            if args.swipe_display:row['swipeDisplay']=args.swipe_display
            if args.blade_plan:row.update(bladePlan=args.blade_plan,bladeLock=args.blade_lock,policyBeforeTerminalGuard=policy_before_guard,bladeHits=raw_native(blade_log))
            if args.spin_display:row['spinDisplay']=args.spin_display
            if args.dash_display:row['dashDisplay']=args.dash_display
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(gzip.compress(json.dumps(row,ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
            print(key,row['end'],row['tick']/60,row['bossHP'],row['cause'],flush=True)
            with bench.LOCK:bench.SESSIONS.pop(sid,None)
        browser.close();host.shutdown()
if __name__=='__main__':main()
