"""Replay first commissions near their entry level using earned equipment."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from runtime import ROOT, runtime
from test_earned_andrius_awakened import replay as andrius
from test_earned_azhdaha_branches import replay as azhdaha
from test_earned_false_moon import replay as false_moon
from test_earned_raiden_flower import replay as raiden
from test_earned_weekly_mechanics import read


SOURCES = {
    'andrius': 'work/earned-inazuma-thunder-pyro/thunder-ready.json',
    'azhdaha': 'work/earned-inazuma-thunder-pyro/thunder-ready.json',
    'raiden': 'work/earned-inazuma-thunder-pyro/pyro-complete.json',
    'false_moon': 'work/earned-nod-snow-border/hunt-lv133.json',
}


def main(names, output):
    weekly = {b['controller']:b for b in read('content/weekly-boss-spawns.json')['weeklyBosses']}
    for name in names:
        target = output/name
        target.mkdir(parents=True, exist_ok=True)
        source = ROOT/SOURCES[name]
        if name=='andrius':
            proof=andrius(source,target,entry=True)
        elif name=='azhdaha':
            engine=runtime()
            driver=engine[0].execute((ROOT/'tools/earned_boss_driver.lua').read_text('utf8'))
            proof=azhdaha(source,engine,driver,weekly[name],('pyro','electro'),target,entry=True)
        elif name=='raiden':
            proof=raiden(source,target,'protected',entry=True)
        else:
            proof=false_moon(source,target,True,3,entry=True)
        assert proof['entryClears']==1 and proof['reportRestored']
        (target/'entry-proof.json').write_text(
            json.dumps(dict(source=SOURCES[name],**proof),ensure_ascii=False,indent=2)+'\n','utf8')


def write_report(output):
    cases = {}
    mechanic_keys = {
        'andrius': ('phases','moves','hpLossDuringLateCasts'),
        'azhdaha': ('phases','completeVariants','safeWaves','travelerTailFieldHits'),
        'raiden': ('charges','slash','downFrames'),
        'false_moon': ('ward','scenes','settlement','exposureTicks','exposureDamage'),
    }
    for name, source in SOURCES.items():
        proof = read(output/name/'entry-proof.json')
        assert proof['source']==source and proof['sourceSha256']==sha256((ROOT/source).read_bytes()).hexdigest()
        assert proof['entryClears']==1 and proof['reportRestored'] and proof['equipmentPreserved']
        cases[name] = {key:proof[key] for key in ('source','sourceSha256','quest','ticks','firstReward','report')}
        cases[name]['loadout'] = proof.get('loadout') or proof['trialLoadout']
        cases[name]['mechanics'] = {key:proof[key] for key in mechanic_keys[name]}

    primal = read(output/'primal-fire-browser.json')
    access = read('evidence/primal-forge-access.json')
    primal_source = 'evidence/natlan-forge-access-save.json'
    assert primal['sourceSha256']==sha256((ROOT/primal_source).read_bytes()).hexdigest()
    assert primal['entryWins']==1 and primal['clearReportRestore'] and primal['equipmentPreserved']
    assert primal['physicalBarrierConfirmed'] and primal['clearedAfterBarrier']
    assert primal['level']==access['level'] and primal['entryLevel']==access['entryLevel']
    cases['primal_fire'] = dict(source=primal_source,sourceSha256=primal['sourceSha256'],
                               level=primal['level'],entryLevel=primal['entryLevel'],
                               route=primal['guide'],firstReward=primal['firstReward'],report=primal['payout'],
                               barrierExposureTicks=primal['firstExposedTicks'],
                               untouchedGearCuts=len(primal['cuts'])-1,
                               pacedWithFeatherRemoved=dict(ticks=access['pacedTicks'],forms={
                                   key:dict(name=view['form'],height=view['height'],weaponRects=len(view['blades']))
                                   for key,view in access['views'].items()}))
    for path,data in (
        ('earned-primal-entry-browser.json',primal),
        ('earned-weekly-entry-mechanics.json',dict(balance='standard',entryReplays=cases)),
    ):
        (ROOT/'evidence'/path).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8')
    print(len(cases),'earned entry replays verified against their source checkpoints.')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    commands=parser.add_mutually_exclusive_group()
    commands.add_argument('--only',choices=SOURCES,nargs='+')
    commands.add_argument('--report',action='store_true',help='Join the Lua replays and the Primal Fire Chrome proof')
    parser.add_argument('--output-dir',type=Path,default=ROOT/'work/weekly-entry-mechanics')
    args=parser.parse_args()
    if args.report:
        write_report(args.output_dir)
    else:
        main(args.only or SOURCES,args.output_dir)
