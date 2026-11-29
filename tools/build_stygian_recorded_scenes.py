"""Record the boss layer of earned Stygian rematches for the world atlas."""

from argparse import ArgumentParser
import json
from pathlib import Path

from runtime import ROOT
from test_earned_beidou_replies import replay as beidou
from test_earned_capitano_finale import replay as capitano
from test_earned_farka_chain import replay as farka
from test_earned_rerir_trials import replay as rerir
from test_earned_ronova_verdict import replay as ronova
from test_earned_wanderer_winds import replay as wanderer
from test_earned_xbalanque_clash import replay as xbalanque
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
WANDERER = (
    ((2,60), {
        '渡り風の残像': ('wind-afterimage','渡り風の突進と残像'),
        '中段の足場で反撃開始': ('platform-recovery','風標を踏んで放浪者を中段に降ろす'),
        '風標1を点灯': ('mark-one','四風の決着・中段の風標を点灯'),
        '風標2を点灯': ('mark-two','四風の決着・中央上段の風標を点灯'),
        '安全門が開く': ('wide-opening','風標2つ・幅160pxの門が開く'),
        '最後の風の直前': ('wide-edge-before','幅160pxの門・中心より右で最後の風を待つ'),
        '最後の風の結果': ('wide-edge-result','幅160pxの門・内側で最後の風を防ぐ'),
        '四風の反撃開始': ('wide-recovery','風標2つ・4秒の反撃が始まる'),
    }),
    ((1,60), {
        '安全門が開く': ('narrow-opening','風標1つ・幅112pxの門が開く'),
        '最後の風の直前': ('narrow-edge-before','幅112pxの門・中心より右で最後の風を待つ'),
        '最後の風の結果': ('narrow-edge-result','幅112pxの門・外側で最後の風を受ける'),
        '四風の反撃開始': ('narrow-recovery','風標1つ・2.5秒の反撃が始まる'),
    }),
    ((1,0), {
        '最後の風の直前': ('narrow-center-before','幅112pxの門・中央で最後の風を待つ'),
        '最後の風の結果': ('narrow-center-result','幅112pxの門・中央で最後の風を防ぐ'),
    }),
)
RONOVA = (
    ((False,), {
        '冥路を進む': ('road-entry','冥路を進む'),
        '冥路の上段': ('road-upper','冥路・上段の足場に着地'),
        '冥路の最後の灯': ('road-end','冥路・最後の灯に到達'),
        '死影1つ目を回収': ('shadow-one','終告・死影を1つ回収'),
        '死影2つ目を回収': ('shadow-two','終告・死影を2つ回収'),
        '終告の安全門が開く': ('gate-opens','終告・安全門が開く'),
        '安全門の内側': ('gate-inside','終告・安全門の内側で裁定を待つ'),
        '終告・裁定を回避': ('gate-safe','終告・安全門で裁定をしのぐ'),
        '終告・反撃開始': ('gate-recovery','終告の後、4.5秒の反撃が始まる'),
    }),
    ((True,), {
        '安全門の外側1': ('gate-outside','終告・旅人が安全門の外側に立つ'),
        '終告・相方に交代': ('companion','終告・一人が倒れ、相方に操作が移る'),
        '安全門の外側2': ('companion-outside','次の終告・相方が安全門の外側に立つ'),
        '復活の灯を消費': ('lamp-spent','二人とも倒れ、復活の灯を1つ使う'),
        '二人が安全な床に復帰': ('returned','2秒後、二人とも安全な床に復帰'),
    }),
)
RERIR = (
    ((3,), {
        '霧1・灯を掲げる': ('lamp-early','霧・早く灯を掲げると結界が残る'),
        '霧2・灯を掲げる': ('lamp-first','霧・赤い輪郭に合わせて灯を掲げる'),
        '霧2・攻撃可能': ('fog-expose-first','結界が弱まり、1.5秒間反撃できる'),
        '霧3・灯を掲げる': ('lamp-second','霧・もう一度、赤い輪郭に合わせて灯を掲げる'),
        '霧3・攻撃可能': ('fog-expose-second','結界が消え、3秒間反撃できる'),
        '霧明け・三重地殴': ('fog-end','霧明け・三重地殴'),
        **{f'試練{i}・中央の足場': (f'trial-{i}-platform',f'第{i}試練・中央の足場で光を回収') for i in (1,2)},
        **{f'試練{i}・最終衝撃': (f'trial-{i}-protected',f'第{i}試練・光3つで最終衝撃を防ぐ') for i in (1,2)},
        **{f'試練{i}・反撃開始': (f'trial-{i}-counter',f'第{i}試練・防いだ後の反撃') for i in (1,2)},
    }),
    ((2,), {
        **{f'試練{i}・最終衝撃': (f'trial-{i}-short',f'第{i}試練・光2つで最終衝撃を受ける') for i in (1,2)},
        **{f'試練{i}・反撃開始': (f'trial-{i}-short-counter',f'第{i}試練・被弾後の反撃') for i in (1,2)},
    }),
)
CAPITANO_STEPS = {'終点の一閃':'slash','低い氷線':'low','高い氷線':'high','最後の扇':'fan'}
CAPITANO = (
    ((True,), {
        '走路固定': ('finale-lock','凍天の終式・走路が固定'),
        '疾走・終点の手前': ('dash','凍天の終式・氷剣を持って疾走'),
        '終点の一閃': ('slash-evade','終点の一閃・範囲外で回避'),
        '低い氷線': ('low-evade','低い氷線・ジャンプで回避'),
        '高い氷線': ('high-evade','高い氷線・床で回避'),
        '最後の扇': ('fan-evade','最後の扇・範囲外で回避'),
        '反撃開始': ('recovery','凍天の終式を終え、4秒の反撃'),
    }),
    ((False,), {
        **{label: (f'{key}-hit',f'{label}・被弾') for label,key in CAPITANO_STEPS.items()},
    }),
)
XBALANQUE_STEPS = {'終点の拳':'punch','左の火帯':'left','右の火帯':'right','締めの太陽拳':'sun'}
XBALANQUE = (
    ((True,), {
        '疾走の走路固定': ('clash-lock','烈日激突・走路が固定'),
        '疾走中の残像': ('dash-afterimage','烈日激突・疾走中の残像'),
        '終点の拳': ('punch-evade','終点の拳・範囲外で回避'),
        '左の火帯': ('left-evade','左の火帯・中央の安全路で回避'),
        '右の火帯': ('right-evade','右の火帯・中央の安全路で回避'),
        '締めの太陽拳': ('sun-evade','締めの太陽拳・範囲外で回避'),
        '反撃開始': ('recovery','烈日激突を終え、3秒の反撃'),
        **{f'烈日連携 {variant}・{i}段目': (f'chain-{variant.lower()}-{i}',f'烈日連携{variant}・{i}段目')
           for variant in ('C','B','A') for i in (1,2)},
    }),
    ((False,), {
        **{label: (f'{key}-hit',f'{label}・被弾') for label,key in XBALANQUE_STEPS.items()},
    }),
)
REPLAYS = (('beidou',beidou,BEIDOU), ('farka',farka,FARKA), ('wanderer',wanderer,WANDERER),
           ('ronova',ronova,RONOVA), ('rerir',rerir,RERIR), ('capitano',capitano,CAPITANO),
           ('xbalanque',xbalanque,XBALANQUE))


def stygian_draws(trip, mode, quality, packed):
    return capture_draws(trip.lua, trip.core, trip.state, mode, quality, packed)


def build(source, only):
    matches = json.loads((ROOT/'content/stygian-matches.json').read_bytes())['matches']
    index = ROOT/'content/stygian-recorded-scenes.json'
    views_by_node = json.loads(index.read_bytes()) if index.is_file() else {}
    results = {}
    for name, replay, routes in REPLAYS:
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
    parser.add_argument('--only',nargs='+',choices=tuple(name for name,_,_ in REPLAYS))
    args = parser.parse_args()
    build(args.from_save,set(args.only or []))
