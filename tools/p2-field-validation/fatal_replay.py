"""Replay only previous unassigned defeats and require complete trace parity."""
import argparse,gzip,hashlib,json,sys,threading
from pathlib import Path
from fatal_catalog import ROOT,HERE,trials

p=argparse.ArgumentParser()
p.add_argument('--game-root',type=Path,required=True)
p.add_argument('--boss',nargs='+')
p.add_argument('--policy')
p.add_argument('--shard',type=int,default=0)
p.add_argument('--shards',type=int,default=1)
p.add_argument('--limit',type=int)
p.add_argument('--set',default='formal')
args=p.parse_args()
sys.path[:0]=[str(ROOT/'tools'),str(args.game_root)]
import measure_p2_boss_web as b
import p2_web_trial
from prepare_p2_stygian import prepare as stygian_prepare

sol=Path('C:/Users/tacky/.codex/worktrees/maple-balance-sim/maple-lua-lab/docs/balance/simulation-beta-v1')
model=json.loads((sol/'proposed-values.json').read_bytes())
source=p2_web_trial.read_proposals
driver=(ROOT/'tools/web_boss_driver.js').read_text(encoding='utf8')
inject=Path(__file__).with_name('fatal_probe.lua').read_text(encoding='utf-8-sig')
cases=[r for r in trials() if not r['prior'] and r['raw']['result']['outcome']=='loss' and (not args.boss or r['boss'] in args.boss) and (not args.policy or r['policy']==args.policy)]
cases=cases[args.shard::args.shards][:args.limit]
def start(row,sid):
    rec=row['raw'];r=rec['result'];setup=rec['setup'];ident=r['bossId'];mode=row['mode']
    kind='weekly' if mode=='weekly' else 'stygian'
    slot=ident if kind=='weekly' else f'{ident}:{mode}'
    prop=next(x for x in model[kind+'_bosses'] if x['id']==slot)
    assert prop['P2']['hp']==r['opening']['bossHp']
    entry=next(e for e in b.roster() if e['bossId']==ident)
    items=setup['artifacts'];items=list(items.values()) if isinstance(items,dict) else items
    def art(owner):
        group=[a for a in items if a['owner']==owner]
        if group:
            a=group[0];return a['itemLv'],a['rarity'],a['enhance'],len(group)
    g=r['gear'];ally=setup['companion'];level=setup['level']
    weapons=json.loads((args.game_root/'content/weapon-settings.json').read_bytes())['items']
    quest=next(x for x in weapons if x['id']==setup['allyWeapon'])['quest']
    env=b.SESSIONS[sid];s=env['state'];C=env['core'];vm=env['lua']
    if quest!=ally+'-join':
        C.action(s,'story_start');s.story.quests[quest]=vm.table_from(dict(status='complete',count=4,cycles=1))
    case=dict(boss=ident,level=level,ally=ally,starterQuest=quest,allyWeapon=setup['allyWeapon'],
              weapon=setup['weapon'],weaponQuest=next(x for x in weapons if x['id']==setup['weapon']).get('quest',ally+'-join'),
              upgrades={'behind':0,'standard':min(5,level//4),'ahead':10}[g],allyUpgrades=5 if g=='ahead' else 0,
              mode=setup['mode'],limit=prop['P2'].get('limit_seconds'),heroItems=art(1),allyItems=art(2),
              expected={'p2':[*setup['actors'],setup['bossHp']]})
    # The per-trial proposal was installed before the server created this VM.
    if kind=='weekly':
        receipt=b.prepare(sid,case,entry,'p2',r['seed'])
        if r['party']=='solo':s.actors[2].hp=0
    else:
        spec=json.loads((args.game_root/'content/stygian-matches.json').read_bytes())['matches'][ident]
        entry.update(level=level,mode=mode)
        receipt=stygian_prepare(b,sid,case,spec,mode,r['seed'],r['party'])
    trace=vm.execute(inject)(C)
    return entry,trace,receipt

with b.LabServer(('127.0.0.1',0),b.Quiet,daily_path=':memory:',ranking_path=':memory:',p2_trial=True) as host,b.sync_playwright() as pw:
    threading.Thread(target=host.serve_forever,daemon=True).start()
    browser=pw.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
    page=browser.new_page()
    page.route('**/probe',lambda route:route.fulfill(status=200,body='<title>Observed playtest</title>',content_type='text/html'))
    page.goto(f'http://127.0.0.1:{host.server_port}/probe')
    folder=HERE/'replays'/args.set;folder.mkdir(exist_ok=True,parents=True)
    for row in cases:
        dest=folder/(row['key']+'.json');r=row['raw']['result']
        expected_driver=row['raw'].get('driverSha256') or row['raw']['sources']['policy/web_boss_driver.js']
        assert hashlib.sha256(driver.encode()).hexdigest()==expected_driver
        if dest.exists():continue
        kind='weekly' if row['mode']=='weekly' else 'stygian'
        slot=r['bossId'] if kind=='weekly' else f"{r['bossId']}:{row['mode']}"
        prop=next(x for x in model[kind+'_bosses'] if x['id']==slot)
        def proposal(root):
            d=source(root);d[kind]=prop;return d
        p2_web_trial.read_proposals=proposal
        sid=page.evaluate("async()=>(await(await fetch('/api/frame',{method:'POST',body:JSON.stringify({steps:0})})).json()).session")
        result=dict(key=row['key'],sourceSha256=row['sha'],policy=row['policy'],seed=r['seed'],traceExpected=r.get('hpMoveTraceSha256'))
        try:
            entry,trace,receipt=start(row,sid)
            assert receipt['actors']==row['raw']['setup']['actors']
            new=page.evaluate(driver,dict(**entry,seed=r['seed'],sid=sid,gear=r['gear'],party=r['party'],skill=r['skill'],maxTicks=36000,decisionTicks=r['decisionTicks'],eventTrace=True,readMechanics=True,collectMoths=True,compactFrames=True))
            keys=['outcome','elapsedTicks','simulatedSeconds','actorHp','bossHp','terminalState','hpMoveTraceSha256','damageEvents','hurtEvents','terminalEvents','mechanicInputs']
            mismatch=[k for k in keys if new.get(k)!=r.get(k)]
            drops=b.native(trace) or []
            result.update(traceObserved=new['hpMoveTraceSha256'],mismatch=mismatch,drops=drops,terminalTick=r['elapsedTicks'],endHp=r['actorHp'])
            fatal=None
            if not mismatch:
                for d in drops:
                    if d['hp']!=[0,0] or len(d['events'])!=1:continue
                    e=d['events'][0]
                    matches=[h for h in r['hurtEvents'] if (h.get('sourceSkill'),h['actor'],h['source'],h['amount'],h['t'])==(e.get('skill'),d['actor'],e['source'],e['amount'],d['t'])]
                    if e.get('skill') and len(matches)==1 and e['amount']>=d['before']>0 and d['after']==0:
                        death=e['t']
                        if (max(r['actorHp'])==0 and 0<=r['simulatedSeconds']-death<=.101 or any(h['kind']=='return' and 0<=h['t']-death<=2/60+.000001 for h in r['terminalEvents'])):
                            fatal=dict(skill=e['skill'],actor=d['actor'],hpBefore=d['before'],hpAfter=0,damage=e['amount'],x=d['x'],y=d['y'],tick=round(death*60),source=e['source'])
            result['fatal']=fatal
        except Exception as e:
            result['error']=str(e)[:500]
        finally:
            with b.LOCK:b.SESSIONS.pop(sid,None)
        dest.write_text(json.dumps(result,separators=(',',':'))+'\n',encoding='utf8')
        print(row['key'],result.get('fatal'),result.get('error',''),flush=True)
    browser.close();host.shutdown()

