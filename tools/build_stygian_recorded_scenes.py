"""Record the boss layer of earned Stygian rematches for the world atlas."""

from argparse import ArgumentParser
import json
from pathlib import Path

from runtime import ROOT
from test_earned_beidou_replies import replay as beidou
from test_earned_farka_chain import replay as farka
from tools.build_stygian_openings import capture_draws
from tools.build_weekly_recorded_scenes import record, write


WORK = ROOT / 'work/stygian-recorded-scenes'
BEIDOU = (
    ((False, False), {
        '構え': ('guard', '北斗・構え'),
        '斬撃の予告': ('quiet-tell', '構えを待つ・見切りの一閃の予告'),
        '斬撃の着弾': ('quiet-hit', '見切りの一閃・被弾'),
        '反撃開始': ('quiet-recovery', '見切りの一閃の後に反撃'),
    }),
    ((False, True), {
        '斬撃の着弾': ('quiet-evade', '見切りの一閃・範囲外へ回避'),
    }),
    ((True, False), {
        '斬撃の予告': ('bait-tell', '構えに打ち込む・誘い返しの予告'),
        '斬撃の着弾': ('bait-hit', '誘い返し・被弾'),
        '返し波の予告': ('wake-tell', '誘い返しに続く返し波の予告'),
        '返し波の着弾': ('wake-hit', '返し波・床で被弾'),
        '反撃開始': ('bait-recovery', '返し波の後に反撃'),
    }),
    ((True, True), {
        '斬撃の着弾': ('bait-evade', '誘い返し・範囲外へ回避'),
        '返し波の着弾': ('wake-jump', '返し波・ジャンプで回避'),
    }),
)
FARKA_IMPACTS = {'突き立て':'plunge', '一撃目':'first', '二撃目':'second'}
FARKA = (
    ((True,), {
        **{f'{variant}・{label}': (f'{variant.lower()}-{key}-evade', f'連係{variant}・{label}を回避')
           for variant in ('B','A') for label,key in FARKA_IMPACTS.items()},
        **{f'{variant}・反撃{i}開始': (f'{variant.lower()}-counter-{i}', f'連係{variant}・反撃{i}開始')
           for variant in ('B','A') for i in (1,2)},
        'B・二連撃の残像': ('b-afterimage','連係B・二連撃の残像'),
    }),
    ((False,), {
        **{f'{variant}・{label}': (f'{variant.lower()}-{key}-contact', f'連係{variant}・{label}に接触')
           for variant in ('B','A') for label,key in FARKA_IMPACTS.items()},
        **{f'{variant}・反撃2開始': (f'{variant.lower()}-after-contact', f'連係{variant}・接触後の反撃')
           for variant in ('B','A')},
    }),
)


def stygian_draws(trip, mode, quality, packed):
    return capture_draws(trip.lua, trip.core, trip.state, mode, quality, packed)


def build(source, only):
    matches = json.loads((ROOT/'content/stygian-matches.json').read_bytes())['matches']
    index = ROOT/'content/stygian-recorded-scenes.json'
    views_by_node = json.loads(index.read_bytes()) if index.is_file() else {}
    results = {}
    for name, replay, routes in (('beidou',beidou,BEIDOU), ('farka',farka,FARKA)):
        if only and name not in only:
            continue
        node = matches[name]['node']
        work = WORK/node
        work.mkdir(parents=True,exist_ok=True)
        frames, batches, views, fights = {}, [], {}, []
        selections = {(args,label):scene for args, route in routes for label,scene in route.items()}
        observe = record(work,frames,batches,views,selections.get,stygian_draws)
        for args, _ in routes:
            def capture(trip, label, *timing):
                observe(trip,(args,label),*timing)

            fights.append(replay(source,work,*args,observe=capture))
        assert len(frames)==len(views)==sum(len(selection) for _,selection in routes), (node,list(frames))
        assert all(win['extremeClears'][1]==win['extremeClears'][0]+1 for win in fights)
        path = f'assets/stygian-atlas/{node}.json'
        write(ROOT/path,dict(batches=batches,frames=frames))
        difficulty = next(mode['name'] for mode in matches[name]['modes'] if mode['id']=='extreme')
        views_by_node[node] = dict(file=path,views=views,difficulty=difficulty)
        results[node] = dict(match=name,atlasFrames=len(frames),bytes=(ROOT/path).stat().st_size,
                             packedBatches=len(batches),fights=fights)
    write(index,views_by_node)
    write(WORK/'lua.json',results)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save',type=Path,default=ROOT/'work/current-atlas-recheck/current-atlas-save.json')
    parser.add_argument('--only',nargs='+',choices=('beidou','farka'))
    args = parser.parse_args()
    build(args.from_save,set(args.only or []))
