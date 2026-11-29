"""Publish packed atlas frames from the earned Dvalin and Andrius rematches."""
from argparse import ArgumentParser
import json
from pathlib import Path

from runtime import ROOT, native
from test_coop_local import expand_rectangles
from test_earned_andrius_awakened import replay as andrius
from test_earned_dvalin_crystal import replay as dvalin

WORK = ROOT/'work/weekly-recorded-scenes'
PROFILES = ('legacy', 'h48c32', 'h32c16')
DVALIN_SCENES = {
    '急降下へ向けて傾く':'dive-tell', '翼をしならせて突進':'dive-strike', '突進から上昇':'dive-rise',
    '前脚を残して首を引く':'bite-tell', '噛みつき':'bite-strike',
    '危険床と安全な足場':'floor', '首を落としてダウン':'crystal-fall', '結晶の露出・1回目':'crystal-open',
    '最初の踏み場に着地':'crystal-step', '首の結晶に命中':'crystal-hit',
    '首と翼を起こす':'crystal-rise', '足元の床まで降下中':'step-lower',
}
ANDRIUS_SCENES = {
    'WA09-予兆':('ice-tell', '覚醒・氷柱落下の予告'),
    'WA09-落下と冷気床':('ice-floor', '覚醒・氷柱と冷気床'),
    'WA10-予兆':('roar-tell', '北風の咆哮・予告'),
    'WA10-一波':('roar-first', '北風の咆哮・一波目'),
    'WA10-二波':('roar-second', '北風の咆哮・二波目'),
    'WA10-三波':('roar-third', '北風の咆哮・三波目'),
    'WA11-予兆':('phantom-tell', '氷影の疾走・予告'),
    'WA11-疾走':('phantom-run', '氷影の疾走'),
    'WA11-接触':('phantom-hit', '氷影の疾走・接触'),
}


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,separators=(',', ':'),sort_keys=True)+'\n','utf8')


def record(work, frames, palette_batches, views, selector):
    batch_ids = {}

    def capture(trip, name, tick, move, move_tick):
        selected = selector(name)
        if not selected:
            return
        key, label = selected
        assert key not in views
        state,core = trip.state,trip.core
        assert state.camera == 0, (state.story.node, state.camera)
        references = {}
        view = dict(label=label,order=len(views),parts=[],move=move,tick=tick,moveTick=move_tick,camera=0)
        item = dict(platforms=native(trip.frame().platforms))
        for profile in ('png', *PROFILES):
            mode = 'sprite' if profile=='png' else 'rect'
            quality = 'legacy' if profile=='png' else profile
            raw = core.captureWeeklyScenery(state,mode,quality)
            reference = native(raw.draws)
            live = iter(native(core.frame(state,mode,quality).draws))
            assert all(any(d==actual for actual in live) for d in reference), (key,profile)
            references[profile] = reference
            if profile=='png':
                assert any(d['kind']=='boss_sprite' for d in reference)
                item[profile] = reference
                continue
            packed = core.captureWeeklyScenery(state,mode,quality,True)
            draws, batches = native(packed.draws), native(packed.rectBatches)
            assert list(expand_rectangles(dict(draws=draws,rectBatches=batches)))==reference, (key,profile)
            for draw in draws:
                if draw['kind']!='rect_runs':
                    continue
                runs = batches[draw['batch']-1]
                signature = tuple(map(tuple, runs))
                if signature not in batch_ids:
                    palette_batches.append(runs)
                    batch_ids[signature] = len(palette_batches)
                draw['batch'] = batch_ids[signature]
            item[profile] = draws
            if profile=='legacy':
                item['standardRectangles'] = sum(d['kind']=='rect' for d in reference)
        write(work/(key+'.json'),dict(platforms=item['platforms'],**references))
        frames[key] = item
        views[key] = view

    return capture


def build(save_root):
    index = ROOT/'content/weekly-recorded-scenes.json'
    views_by_node=json.loads(index.read_bytes()) if index.is_file() else {}
    results={}
    cases=(
        ('dvalin-sky-arena','earned-dvalin/first/dvalin-complete.json',
         lambda src, dst, observe: dvalin(src,dst,True,weapon='SW04',observe=observe),
         lambda label:(DVALIN_SCENES[label],label) if label in DVALIN_SCENES else None, len(DVALIN_SCENES)),
        ('andrius-wolf-ring','earned-andrius-rematch/first-expert-save.json',
         lambda src, dst, observe: andrius(src,dst,weapon='SW07',observe=observe),
         ANDRIUS_SCENES.get, len(ANDRIUS_SCENES)),
    )
    for node,seed,replay,selector,expected in cases:
        frames, batches, views = {}, [], {}
        work = WORK/node
        work.mkdir(parents=True,exist_ok=True)
        source=(save_root/seed).resolve()
        outcome=replay(source,work,record(work,frames,batches,views,selector))
        assert len(frames)==len(views)==expected, (node, list(frames), expected)
        assert outcome['expertClears'][1] == outcome['expertClears'][0]+1
        path = f'assets/weekly-atlas/{node}.json'
        write(ROOT/path,dict(batches=batches,frames=frames))
        views_by_node[node]=dict(file=path,views=views)
        results[node]=dict(source=seed,atlasFrames=len(frames),packedBatches=len(batches),
                           bytes=(ROOT/path).stat().st_size,**outcome)
    write(index,views_by_node)
    write(WORK/'lua.json',results)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--save-root',type=Path,default=ROOT/'work')
    build(parser.parse_args().save_root)
