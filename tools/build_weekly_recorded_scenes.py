"""Publish packed atlas frames from earned weekly boss rematches."""
from argparse import ArgumentParser
import json
from pathlib import Path

from runtime import ROOT, native, runtime
from test_coop_local import expand_rectangles
from test_earned_andrius_awakened import replay as andrius
from test_earned_azhdaha_branches import names as element_names, pairs, replay as azhdaha
from test_earned_childe_riptide import replay as childe
from test_earned_dvalin_crystal import replay as dvalin
from test_earned_weekly_mechanics import expert_rematch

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


CHILDE_SCENES = {
    'early': {
        '水弓を引く': ('bow-tell','水弓の四連射・溜め'),
        **{f'水弓・{i}射目': (f'bow-{i}',f'水弓の四連射・{i}射目') for i in range(1,5)},
        '第2形態への変身': ('electro-charge','邪眼解放・変身の始まり'),
        '第2形態の姿': ('electro-form','邪眼解放・雷形態'),
        '雷断流を受ける': ('electro-mark','雷断流が付く'),
        '追雷の予告': ('lightning-tell','追雷落撃・予告'),
        '金灯で断流を解除': ('early-cleanse','位置固定前に金灯で解除'),
        '追雷後の反撃開始': ('early-counter','追雷を中止させて反撃'),
        '第3形態への変身': ('foul-charge','魔王武装・変身の始まり'),
        '第3形態の姿': ('foul-form','魔王武装・第三形態'),
    },
    'late-evade': {
        '追雷の落下地点が固定': ('lightning-lock','追雷の落下位置が固定'),
        '金灯で断流を解除': ('late-cleanse','位置固定後に金灯で解除'),
        '固定位置への落撃': ('lightning-evaded','固定位置への落撃・範囲外へ回避'),
        '追雷後の反撃開始': ('late-counter','避けた後に反撃'),
    },
    'late-hit': {
        '固定位置への落撃': ('lightning-hit','固定位置への落撃・被弾と印の再付与'),
    },
}
AZHDAHA_SCENES = {
    '地裂-59': ('fissure-tell','岩顎の地裂・予告'),
    '地裂-75': ('fissure-strike','岩顎の地裂・踏み込み'),
    '地裂-144': ('fissure-settle','岩顎の地裂・反撃の隙'),
    'WZ09-1': ('first-absorb','最初の地脈吸収'),
    'WZ09-2': ('second-absorb','二度目の地脈吸収'),
    'WZ10': ('roar','地脈の咆哮'),
    'WZ11': ('shards','元素結晶の射出'),
    'WZ12': ('tail','尾だけを露出する戦場'),
    '露出した尾への反撃': ('tail-recovery','露出した尾への反撃'),
    '安全帯-60': ('lane-tell','雷の尾戦・次の安全帯を予告'),
    '安全帯-180': ('lane-first','雷の尾戦・一波目の安全帯'),
    '安全帯-300': ('lane-second','雷の尾戦・二波目の安全帯'),
    '安全帯-420': ('lane-third','雷の尾戦・三波目の安全帯'),
}


def childe_scene(value):
    route,label = value.split('/',1)
    return CHILDE_SCENES[route].get(label)


def azhdaha_scene(value):
    branch,label = value.split('/',1)
    first,second = branch.split('-')
    key,title = AZHDAHA_SCENES[label]
    elements = f'{element_names[first]}＋{element_names[second]}'
    return f'{branch}-{key}',f'{elements}・{title}'


def replay_childe(source, work, observe):
    fights = []
    for route in CHILDE_SCENES:
        following = work/f'{route}-save.json'
        def sample(trip,label,tick,move,move_tick):
            observe(trip,f'{route}/{label}',tick,move,move_tick)
        fights.append(childe(source,work,route,weapon='SW05',next_save=following,observe=sample))
        source = following
    return dict(controller='childe',expertClears=[fights[0]['expertClears'][0],fights[-1]['expertClears'][1]],fights=fights)


def replay_azhdaha(source, work, observe):
    engine = runtime()
    driver = engine[0].execute((ROOT/'tools/earned_boss_driver.lua').read_text('utf8'))
    specs = json.loads((ROOT/'content/weekly-boss-spawns.json').read_bytes())['weeklyBosses']
    spec = next(row for row in specs if row['controller']=='azhdaha')
    # Let the opening card finish before dealing damage, so the next
    # absorption does not replace its recovery frame.
    trip,slot,*_ = expert_rematch(source,engine,spec,'azhdaha_pair:pyro:cryo',weapon='SW07')
    fissure_ticks = {59,75,144}
    seen = set()
    def hold_opening(tick,stage,move,move_tick):
        if move=='WZ01' and move_tick in fissure_ticks and move_tick not in seen:
            observe(trip,f'pyro-cryo/地裂-{move_tick}',tick,move,move_tick)
            seen.add(move_tick)
    controls = trip.lua.table(sample=hold_opening,canAttack=lambda:False)
    driver(trip.core,trip.state,slot,'weekly',420,'mechanics',controls)
    assert seen == fissure_ticks and slot.primary.hp==slot.primary.maxhp
    fights = []
    for pair in pairs:
        branch = '-'.join(pair)
        following = work/f'{branch}-save.json'
        def sample(trip,label,tick,move,move_tick):
            observe(trip,f'{branch}/{label}',tick,move,move_tick)
        fights.append(azhdaha(source,engine,driver,spec,pair,work,weapon='SW07',next_save=following,observe=sample))
        source = following
    return dict(controller='azhdaha',expertClears=[fights[0]['expertClears'][0],fights[-1]['expertClears'][1]],fights=fights)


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
        camera = state.camera
        references = {}
        view = dict(label=label,order=len(views),parts=[],move=move,tick=tick,moveTick=move_tick,camera=camera)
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
                assert reference and all(d['kind'] in ('boss_sprite','rect','text','effect') for d in reference)
                item[profile] = reference
                continue
            packed = core.captureWeeklyScenery(state,mode,quality,True)
            draws, batches = native(packed.draws), native(packed.rectBatches) or []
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
        write(work/(key+'.json'),dict(platforms=item['platforms'],camera=camera,**references))
        frames[key] = item
        views[key] = view

    return capture


def build(save_root, only):
    index = ROOT/'content/weekly-recorded-scenes.json'
    views_by_node=json.loads(index.read_bytes()) if index.is_file() else {}
    results={}
    cases=(
        ('dvalin','dvalin-sky-arena','earned-dvalin/first/dvalin-complete.json',
         lambda src, dst, observe: dvalin(src,dst,True,weapon='SW04',observe=observe),
         lambda label:(DVALIN_SCENES[label],label) if label in DVALIN_SCENES else None, len(DVALIN_SCENES)),
        ('andrius','andrius-wolf-ring','earned-andrius-rematch/first-expert-save.json',
         lambda src, dst, observe: andrius(src,dst,weapon='SW07',observe=observe),
         ANDRIUS_SCENES.get, len(ANDRIUS_SCENES)),
        ('childe','childe-golden-house-arena','earned-childe-golden-house/childe-weekly-save.json',
         replay_childe, childe_scene, sum(len(route) for route in CHILDE_SCENES.values())),
        ('azhdaha','azhdaha-dragon-seal-arena','earned-azhdaha-rematches/first-expert-save.json',
         replay_azhdaha, azhdaha_scene, 4*6+2*4+3),
    )
    for name,node,seed,replay,selector,expected in cases:
        if only and name not in only:
            continue
        frames, batches, views = {}, [], {}
        work = WORK/node
        work.mkdir(parents=True,exist_ok=True)
        source=(save_root/seed).resolve()
        outcome=replay(source,work,record(work,frames,batches,views,selector))
        assert len(frames)==len(views)==expected, (node, list(frames), expected)
        assert outcome['expertClears'][1] == outcome['expertClears'][0]+len(outcome.get('fights',[outcome]))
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
    parser.add_argument('--only',nargs='+',choices=('dvalin','andrius','childe','azhdaha'))
    args=parser.parse_args()
    build(args.save_root,set(args.only or []))
