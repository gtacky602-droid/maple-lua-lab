"""Publish packed atlas frames from earned weekly boss rematches."""
from argparse import ArgumentParser
import json
from pathlib import Path

from runtime import ROOT, native, runtime
from test_coop_local import expand_rectangles
from test_earned_andrius_awakened import replay as andrius
from test_earned_apep_domes import replay as apep
from test_earned_azhdaha_branches import names as element_names, pairs, replay as azhdaha
from test_earned_childe_riptide import replay as childe
from test_earned_dvalin_crystal import replay as dvalin
from test_earned_false_moon import replay as false_moon, replay_rewind
from test_earned_heretic_chant import replay as heretic
from test_earned_knave_feast import replay as knave
from test_earned_narwhal_return import replay as narwhal
from test_earned_primal_gate import replay as primal_fire
from test_earned_raiden_flower import replay as raiden
from test_earned_shouki_outcomes import replay as shouki
from test_earned_signora_release import replay as signora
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
SIGNORA_SCENES = {
    'release': {
        '氷形態': ('cryo', '淑女・氷形態'),
        '氷の繭': ('cocoon', '氷の繭が閉じる'),
        **{f'紅蓮蛾の一撃 {i}': (f'moth-{i}', f'紅蓮蛾の一撃・{i}回目') for i in range(1, 5)},
        '焔蝶の羽化・45': ('cocoon-break', '焔蝶の羽化・繭が割れる'),
        '焔蝶の羽化・132': ('flame-rise', '焔蝶の羽化・炎形態が立ち上がる'),
        '炎形態': ('pyro', '淑女・炎形態'),
        '焼尽の雨で火床が残る': ('rain', '焼尽の雨・残る火床'),
        '霜眼の長押し50%': ('frost-hold', '霜眼・長押し50%'),
        '左の霜眼を長押しして放出': ('frost-release', '霜眼の放出・近くの火床を消去'),
        '装置前の火床と温度': ('frost-after', '放出後・火床1か所'),
        '灰燼の竜巻': ('tornado', '灰燼の竜巻'),
        '竜巻後の反撃開始': ('tornado-counter', '竜巻が止み、反撃できる'),
    },
    'passive': {
        '装置前の火床と温度': ('frost-passive', 'そばで冷却・火床2か所'),
    },
}
RAIDEN_SCENES = {
    'protected': {
        **{f'WR01・{i}': (f'naginata-{i}', f'薙刀の三連・{i}段目') for i in range(1, 4)},
        '悪曜の顕現・60': ('armor-transition', '悪曜の顕現・変身の途中'),
        '悪曜の顕現・150': ('armor-emerge', '悪曜の顕現・強化姿'),
        'WR10・1': ('arm-first', '魔腕の薙ぎ・一段目'),
        'WR10・2': ('arm-second', '魔腕の薙ぎ・二段目'),
        '追念の花蕊・75': ('flower-open', '追念の花蕊が開く'),
        '追念の花蕊・360': ('flower-filled', '追念の花蕊・充填済み'),
        '大太刀の直前': ('inside-before', '充填済み・保護域内で大太刀を待つ'),
        '大太刀の判定': ('inside-slash', '充填済み・保護域内で防御'),
        '装甲崩壊・攻撃可能': ('collapse', '装甲崩壊・反撃できる'),
        '装甲修復': ('repair', '装甲修復'),
        '復帰': ('normal-return', '通常姿に復帰'),
    },
    'outside': {
        '大太刀の直前': ('outside-before', '充填済み・保護域外で大太刀を待つ'),
        '大太刀の判定': ('outside-slash', '充填済み・保護域外で被弾'),
    },
    'empty': {
        '追念の花蕊・360': ('flower-empty', '追念の花蕊・未充填'),
        '大太刀の直前': ('empty-before', '未充填・大太刀の直前'),
        '大太刀の判定': ('empty-slash', '未充填・花蕊のそばで被弾'),
    },
}
SHOUKI_SCENES = {
    'core': {
        'くびれから上の開戦': ('torso', 'くびれから上の開戦'),
        '巨腕・66': ('arm-before', '炎氷の巨腕・片腕を引く'),
        '巨腕・90': ('arm-1', '炎氷の巨腕・一段目'),
        '巨腕・168': ('arm-2', '炎氷の巨腕・二段目'),
        '双掌・72': ('palm-left', '双掌の雷震・左腕'),
        '双掌・120': ('palm-right', '双掌の雷震・右腕'),
        '双掌・168': ('palm-both', '双掌の雷震・両腕'),
        '装甲起動の途中': ('armor-rise', '装甲起動'),
        '装甲戦': ('armor', '装甲起動後の上半身'),
        '端末を発射': ('armor-shot', '新式ヴォイド端末・装甲への射撃'),
        '滅度機4基が出現': ('pods', '滅度機の試練・4基が出現'),
        **{f'滅度機を破壊 {i}': (f'pod-{i}', f'滅度機・{i}基目を破壊') for i in range(1, 5)},
        '試練の胸部を照準': ('core-aim', '胸部の弱点を照準'),
        '試練で端末弾が飛行中': ('core-flight', '胸部への弾が飛行中'),
        '胸部に射撃が命中': ('core-hit', '胸部への射撃が命中'),
        '攻撃機会10秒': ('core-opening', '神機崩落・10秒の攻撃機会'),
        '本体へ反撃': ('core-counter', '露出した本体へ反撃'),
    },
    'timeout': {
        '試練の時間切れ': ('trial-timeout', '滅度機が2基残り、試練の時間切れ'),
        '刹那生滅が命中': ('time-strike', '時間切れ・刹那生滅が命中'),
        '装甲0で戦闘に戻る': ('armor-depleted', '装甲0の状態で戦闘再開'),
        '本体へ反撃': ('retry-counter', '戦闘再開後に本体へ反撃'),
        '再試練の滅度機4基': ('retry-pods', '再試練・滅度機4基が出現'),
        '滅度機を破壊 6': ('retry-pods-clear', '再試練・4基すべてを破壊'),
        '試練の胸部を照準': ('retry-aim', '再試練・胸部を照準'),
        '胸部に射撃が命中': ('retry-hit', '再試練・胸部への射撃が命中'),
    },
}
APEP_SCENES = {
    'covered': {
        '暗色の守護者': ('dark', '暗色の守護者'),
        '長躯の薙ぎ・60': ('dark-windup', '長躯の薙ぎ・首と胴で溜める'),
        '長躯の薙ぎ・84': ('dark-sweep', '長躯の薙ぎ・振り抜く'),
        '露出した心': ('expose', '心が露出する'),
        '心の防衛開始': ('defense', '心の防衛が始まる'),
        '接近する増殖体': ('proliferations', '増殖体が心に接近'),
        '防衛の進行50%': ('half-defense', '心の防衛・進行50%に到達'),
        '原初の蘇生': ('rebirth', '原初の蘇生'),
        '緑の守護者': ('prime', '緑の守護者'),
        '保護域の準備': ('dome-prepare', '余波に備えてドームが現れる'),
        'ドームで最初の余波を防ぐ': ('wave-one', 'ドームで一波目を防ぐ'),
        '余波・2波目': ('wave-two', 'ドームで二波目を防ぐ'),
        '余波・3波目': ('wave-three', 'ドームで三波目を防ぐ'),
        '最後の余波の直前': ('inside-before', 'ドームの内側・最後の余波の直前'),
        '最後の余波': ('inside-pulse', 'ドームの内側・最後の余波を防ぐ'),
        '余波後の脱力': ('weaken-start', '余波が止み、守護者が体を折り畳む'),
        '8秒の攻撃機会': ('weak-opening', '余波後の脱力・8秒の攻撃機会'),
    },
    'outside': {
        '最後の余波の直前': ('outside-before', 'ドームの外側・最後の余波の直前'),
        '最後の余波': ('outside-pulse', 'ドームの外側・最後の余波で被弾'),
    },
}
NARWHAL_SCENES = {
    'interrupt': {
        '星海の開幕': ('star-sea-opening', '星海の開幕'),
        '水面から浮上': ('surfacing', '巨鯨の飛び込み・水面から浮上'),
        '飛び込み・高い位置': ('breach', '巨鯨の飛び込み・高い位置'),
        '飛び込み・星海へ戻る': ('dive', '巨鯨の飛び込み・星海へ戻る'),
        '渦の眼・受付中': ('vortex-eye', '渦の眼・攻撃の受付中'),
        '呑み込みの予備動作': ('swallow-tell', '呑み込みの予備動作'),
        '下顎を開いて呑み込む': ('swallow', '下顎を開いて呑み込む'),
        '腹中へ移動': ('inner-entry', '星海から腹中へ移動'),
        '幻形の核・受付開始': ('kernel-open', '幻形の核・5秒の受付開始'),
        **{f'幻形の核・{i}回命中': (f'kernel-{i}', f'幻形の核・通常攻撃{i}回命中') for i in range(1, 4)},
        '幻形の核・判定結果': ('kernel-stop', '幻形の核・4回命中で中断'),
        '星海へ帰還': ('return', '腹中から星海へ帰還'),
        '帰還時の鯨へのダメージ': ('return-hit', '帰還時の損傷・鯨に440ダメージ'),
        '反撃開始': ('exposure', '巨鯨の衰弱・10秒の反撃'),
        '衰弱を終え尾を振り始める': ('rise', '衰弱を終え、尾を振る'),
    },
    'missed': {
        '幻形の核・判定結果': ('kernel-missed', '幻形の核・受付終了'),
        '受付終了後・獣の襲来': ('phantom-charge', '核の受付終了後・獣の襲来'),
        '獣の襲来後の隙': ('phantom-recovery', '獣の襲来後の隙'),
    },
}
KNAVE_SCENES = {
    'interrupt': {
        '片鎌': ('single', '片鎌の構え'),
        '鎌刃の二連・46': ('scythe-tell', '鎌刃の二連・鎌を引く'),
        '鎌刃の二連・60': ('scythe-first', '鎌刃の二連・一段目'),
        '鎌刃の二連・102': ('scythe-second', '鎌刃の二連・二段目'),
        '凶月の羽化・60': ('transform-start', '凶月の羽化・片鎌から変身'),
        '凶月の羽化・144': ('transform-double', '凶月の羽化・双鎌が現れる'),
        '凶月・双鎌': ('double', '凶月・双鎌'),
        '旅人に命の契約': ('contract', '旅人に命の契約が付く'),
        '返済灯で契約を返済': ('repay', '返済灯・1回目の返済'),
        '完済して羽印を取得': ('feather', '完済して羽印を取得'),
        '赤宴・前方奔流の予兆': ('feast-tell', '赤宴・前方奔流の予兆'),
        '羽印で中断できる時間': ('feast-interrupt-window', '羽印で赤宴を中断できる時間'),
        '断宴・3.6秒の反撃': ('feast-stopped', '羽印で赤宴を中断・3.6秒の反撃'),
    },
    'evade': {
        '前方奔流の判定中': ('feast-first', '羽印を温存・前方奔流を範囲外から回避'),
        '前方奔流の二段目': ('feast-second', '羽印を温存・前方奔流の二段目も回避'),
        '前方奔流が収まる': ('feast-ended', '前方奔流が収まり、羽印を保持'),
    },
}
PRIMAL_SCENES = {
    'broken': {
        '炎剣の開幕': ('opening', '炎剣の開幕・橙と紫の翼'),
        '紫焔の四珠・50': ('purple-windup', '紫焔の四珠・紫の翼を引く'),
        '紫焔の四珠・90': ('purple-fire', '紫焔の四珠・紫の翼を開く'),
        '紫焔の四珠・132': ('purple-follow', '紫焔の四珠・翼が追従する'),
        '焔剣の落断・84': ('sword-windup', '焔剣の落断・橙の翼を引く'),
        '焔剣の落断・108': ('sword-strike', '焔剣の落断・振り下ろす'),
        '障壁・受付開始': ('barrier-open', '刺剣の障壁・12秒の受付開始'),
        '障壁・地を這う衝撃波': ('barrier-wave', '障壁・地を這う衝撃波'),
        '障壁破壊': ('barrier-broken', '刺剣の障壁を破壊'),
        '最初の反撃・開始': ('opening-counter', '翼が下がり、8秒の反撃が始まる'),
        '最初の反撃・終了': ('opening-end', '反撃の終了・体勢を戻す'),
        '双剣に切り替わる': ('double', '焔雨のあと双剣に切り替わる'),
        '左・中央・右の三柱': ('three-pillars', '左・中央・右に三柱が出現'),
        **{f'白線の予告 {i}回目': (f'cut-{i}-before', f'床切断・{i}回目の予告') for i in range(1,4)},
        **{f'足場切断 {i}回目': (f'cut-{i}-after', f'床切断・{i}回目の足場') for i in range(1,4)},
    },
    'expired': {
        '障壁・時間切れ': ('barrier-expired', '刺剣の障壁が時間切れ'),
        '障壁・時間切れの大玉': ('barrier-orb', '時間切れの大玉が旅人に命中'),
    },
}
FALSE_MOON_SCENES = {
    'full': {
        '柱と衝撃の予告': ('ward-tell', '偽月の衝撃・柱の保護を予告'),
        '青い枠で衝撃を防ぐ': ('ward-protected', '柱の青い枠の内側で衝撃を防ぐ'),
        '中央に裂け目が開く': ('rift-opens', '中央に裂け目が開く'),
        '裂け目・入場確認': ('rift-enter', '裂け目に入り、異界へ移る'),
        '異界へ移動': ('inner-entry', '異界に到着'),
        '異界の三擬影': ('three-shadows', '異界に現れる三擬影'),
        '外界へ帰還': ('return', '擬影3体を倒して外界へ帰還'),
        '帰還時に本体へ損傷': ('return-three', '帰還時の損傷・本体に408ダメージ'),
        '帰還後の反撃・開始': ('exposure', '異界崩落・6秒の反撃が始まる'),
        '帰還後の反撃・終了': ('recovery', '6秒の反撃が終わる'),
    },
    'early': {
        '保護の外で衝撃が命中': ('ward-hit', '柱の保護範囲外で衝撃を受ける'),
        '右端の出口から帰還': ('inner-exit', '擬影1体を倒し、右端の出口へ'),
        '外界へ帰還': ('return-early', '擬影1体で早期帰還'),
        '帰還時に本体へ損傷': ('return-one', '早期帰還の損傷・本体に136ダメージ'),
        '帰還後の反撃・開始': ('early-exposure', '早期帰還後も6秒間反撃できる'),
    },
    'missed': {
        '裂け目・受付終了': ('rift-missed', '外界にとどまり、裂け目の受付が終了'),
    },
}
FALSE_MOON_REWIND = {
    '回帰の開始': ('rewind-start', '偽月の回帰が始まる'),
    '月輪の逆回転': ('moon-reverse', '月輪が逆方向へ回る'),
    '回復の直前': ('rewind-before', '回帰による回復の直前'),
    'HPが回復': ('rewind-healed', '偽月の回帰・HPが340回復'),
}
HERETIC_SCENES = {
    'stopped': {
        '座標の折返し・60': ('fold-tell','座標の折返し・転位前の溜め'),
        '座標の折返し・72': ('fold-step','座標の折返し・転位'),
        '座標の折返し・88': ('fold-echo','座標の折返し・元の位置に残光'),
        '光背の構築': ('halo','第二形態・光背を構築'),
        **{f'三重の低潮・{tick}': (f'tide-{i}',f'三重の低潮・{i}波目') for i,tick in enumerate((108,198,288),1)},
        '左右の結合点': ('anchors','詠唱開始・左右の結合点'),
        '最初の押し壁': ('floor-hole','床側に穴がある最初の押し壁'),
        **{f'結合点・残り{i}回': (f'anchor-{i}',f'結合点・残り{i}回') for i in (2,1)},
        '結合点が壊れ、押し壁が消える': ('anchor-break','結合点を破壊、押し壁が消える'),
        **{f'詠唱・残り{i}回': (f'chant-{i}',f'本体への命中・詠唱の残り{i}回') for i in (12,1)},
        '詠唱中断': ('chant-stop','24回命中して詠唱を中断'),
        '反撃開始': ('exposure','詠唱崩れ・12秒の反撃が始まる'),
        '反撃終了': ('recovery','12秒の反撃が終わる'),
    },
    'open-expired': {
        '詠唱の期限切れ': ('open-expired','結合点を壊した状態で時間切れ'),
        '腐敗の衝撃が命中': ('open-shock','結合点を壊した場合・腐敗の衝撃'),
    },
    'closed-expired': {
        '床側の穴を押されずに通過': ('floor-crossing','床側の穴を旅人が通る'),
        '穴が上段に移った押し壁': ('upper-hole','上段に穴がある押し壁'),
        '押し壁で旅人が後退': ('wall-push','穴の外で押し壁に押される'),
        '詠唱の期限切れ': ('closed-expired','結合点を残した状態で時間切れ'),
        '腐敗の衝撃が命中': ('closed-shock','結合点を残した場合・腐敗の衝撃'),
    },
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


def earned_routes_case(name, node, seed, replay, scenes, arguments, weapon):
    def replay_routes(source, work, observe):
        fights = []
        for route, argument in zip(scenes, arguments, strict=True):
            following = work / f'{route}-save.json'

            def sample(trip, label, tick, move, move_tick, traveler=None):
                observe(trip, f'{route}/{label}', tick, move, move_tick, traveler)

            fights.append(replay(source, work, argument, weapon=weapon, next_save=following, observe=sample))
            source = following
        return dict(controller=name, expertClears=[fights[0]['expertClears'][0], fights[-1]['expertClears'][1]],
                    fights=fights)

    def select(value):
        route, label = value.split('/', 1)
        return scenes[route].get(label)

    return name, node, seed, replay_routes, select, sum(len(route) for route in scenes.values())


def replay_false_moon_atlas(source, output, route, *, weapon, next_save, observe):
    take_cover, shadow_goal = route
    return false_moon(source, output, take_cover, shadow_goal, weapon=weapon, next_save=next_save, observe=observe)


def replay_heretic_atlas(source, output, route, *, weapon, next_save, observe):
    break_anchor, interrupt = route
    return heretic(source, output, break_anchor, interrupt, weapon=weapon, next_save=next_save, observe=observe)


def false_moon_case(save_root):
    name, node, seed, replay, selector, expected = earned_routes_case(
        'false_moon', 'nod-false-moon-court', 'earned-false-moon/first/false-moon-complete.json',
        replay_false_moon_atlas, FALSE_MOON_SCENES, ((True, 3), (False, 1), (False, None)), 'SW07')

    def replay_with_rewind(source, work, observe):
        outcome = replay(source, work, observe)
        # This earned save supplies the critical hit that crosses the single-hit threshold.
        rewind_seed = 'current-atlas-recheck/current-atlas-save.json'

        def sample(trip, label, tick, move, move_tick):
            observe(trip, f'rewind/{label}', tick, move, move_tick)

        rewind = replay_rewind(save_root/rewind_seed, work, observe=sample)
        outcome['separateRewind'] = dict(source=rewind_seed, **rewind)
        return outcome

    def select(value):
        if value.startswith('rewind/'):
            return FALSE_MOON_REWIND.get(value.removeprefix('rewind/'))
        return selector(value)

    return name, node, seed, replay_with_rewind, select, expected + len(FALSE_MOON_REWIND)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,separators=(',', ':'),sort_keys=True)+'\n','utf8')


def weekly_draws(trip, mode, quality, packed):
    core, state = trip.core, trip.state
    frame = core.captureWeeklyScenery(state,mode,quality,packed)
    draws = native(frame.draws) or []
    if not packed:
        live = iter(native(core.frame(state,mode,quality).draws))
        assert all(any(draw==actual for actual in live) for draw in draws)
    return draws, native(frame.rectBatches) or []


def record(work, frames, palette_batches, views, selector, scenery=weekly_draws):
    batch_ids = {}

    def capture(trip, name, tick, move, move_tick, traveler=None):
        selected = selector(name)
        if not selected:
            return
        key, label = selected
        assert key not in views
        camera = trip.state.camera
        references = {}
        view = dict(label=label,order=len(views),parts=[],move=move,tick=tick,moveTick=move_tick,camera=camera)
        if traveler is not None:
            view['traveler'] = traveler
        item = dict(platforms=native(trip.frame().platforms))
        for profile in ('png', *PROFILES):
            mode = 'sprite' if profile=='png' else 'rect'
            quality = 'legacy' if profile=='png' else profile
            reference, _ = scenery(trip,mode,quality,False)
            references[profile] = reference
            if profile=='png':
                assert all(d['kind'] in ('boss_sprite','rect','text','effect') for d in reference), key
                item[profile] = reference
                continue
            draws, batches = scenery(trip,mode,quality,True)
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
    specs = {row['node']:row for row in json.loads((ROOT/'content/weekly-boss-spawns.json').read_bytes())['weeklyBosses']}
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
        earned_routes_case('signora', 'signora-ten-shrine-arena', 'earned-signora-ten-shrine/signora-weekly-save.json',
                           signora, SIGNORA_SCENES, (True, False), 'SW05'),
        earned_routes_case('raiden', 'raiden-thunder-echo-arena', 'earned-raiden-thunder-echo/raiden-weekly-save.json',
                           raiden, RAIDEN_SCENES, ('protected', 'outside', 'empty'), 'SW07'),
        earned_routes_case('shouki', 'shouki-godmaking-arena', 'earned-shouki-workshop/shouki-weekly-save.json',
                           shouki, SHOUKI_SCENES, (False, True), 'SW05'),
        earned_routes_case('apep', 'apep-oasis-heart-arena', 'earned-apep-oasis/apep-weekly-save.json',
                           apep, APEP_SCENES, (True, False), 'SW07'),
        earned_routes_case('narwhal', 'narwhal-star-sea', 'earned-narwhal/first/narwhal-complete.json',
                           narwhal, NARWHAL_SCENES, (True, False), 'SW07'),
        earned_routes_case('knave', 'knave-crimson-court', 'earned-knave/first/knave-complete.json',
                           knave, KNAVE_SCENES, (True, False), 'SW07'),
        earned_routes_case('primal_fire', 'primal-fire-sundered-forge', 'earned-primal-fire/first/primal-complete.json',
                           primal_fire, PRIMAL_SCENES, (True, False), 'SW07'),
        false_moon_case(save_root),
        earned_routes_case('heretic','sumeru-heretic-lattice','earned-heretic/first/heretic-complete.json',
                           replay_heretic_atlas,HERETIC_SCENES,((True,True),(True,False),(False,False)),'SW07'),
    )
    for name,node,seed,replay,selector,expected in cases:
        if only and name not in only:
            continue
        arena_nodes = [node]
        if specs[node].get('innerNode'):
            arena_nodes.append(specs[node]['innerNode'])
        recordings = {}
        recorders = {}
        for arena in arena_nodes:
            frames, batches, views = {}, [], {}
            recordings[arena] = (frames, batches, views)
            work = WORK/arena
            work.mkdir(parents=True,exist_ok=True)
            recorders[arena] = record(work,frames,batches,views,selector)

        def capture(trip, *args):
            recorders[trip.state.story.node](trip, *args)

        source=(save_root/seed).resolve()
        outcome=replay(source,WORK/node,capture)
        captured = sum(len(frames) for frames, _, _ in recordings.values())
        assert captured==expected, (node, {arena:list(parts[0]) for arena,parts in recordings.items()}, expected)
        assert outcome['expertClears'][1] == outcome['expertClears'][0]+len(outcome.get('fights',[outcome]))
        arena_bytes = {}
        for arena, (frames, batches, views) in recordings.items():
            assert frames and frames.keys()==views.keys(), arena
            path = f'assets/weekly-atlas/{arena}.json'
            write(ROOT/path,dict(batches=batches,frames=frames))
            views_by_node[arena]=dict(file=path,views=views)
            arena_bytes[arena] = (ROOT/path).stat().st_size
        results[node]=dict(source=seed,atlasFrames=captured,
                           packedBatches=sum(len(batches) for _,batches,_ in recordings.values()),
                           bytes=sum(arena_bytes.values()),**outcome)
        if len(arena_nodes)>1:
            results[node]['arenaBytes'] = arena_bytes
    write(index,views_by_node)
    write(WORK/'lua.json',results)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--save-root',type=Path,default=ROOT/'work')
    parser.add_argument('--only',nargs='+',choices=('dvalin','andrius','childe','azhdaha','signora','raiden','shouki','apep',
                                                   'narwhal','knave','primal_fire','false_moon','heretic'))
    args=parser.parse_args()
    build(args.save_root,set(args.only or []))
