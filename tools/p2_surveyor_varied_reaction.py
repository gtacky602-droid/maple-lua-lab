"""Apply a reproducible per-cast reaction schedule to the Surveyor browser driver."""
from pathlib import Path


def varied_reaction(script, pulse):
    def replace(old, new):
        nonlocal script
        if script.count(old) != 1:
            raise ValueError(f'Missing or duplicate Surveyor driver anchor: {old[:70]}')
        script = script.replace(old, new)

    selector = Path(__file__).with_name('p2_surveyor_reaction_curve.js').read_text(encoding='utf8')
    replace('const screens=[];', selector+'\n  const screens=[];')
    replace('screens.push({tick:elapsedTicks, frame:f, view:v});',
            'screens.push({tick:elapsedTicks, frame:f, view:v, delay:screenDelay(v,elapsedTicks)});')
    replace('screens[1].tick <= elapsedTicks - reaction) screens.shift();',
            'screens[1].tick + screens[1].delay <= elapsedTicks) screens.shift();\n    reaction = screens[0].delay;')
    # The fixed pulse policy schedules its key from a newly displayed outline.
    # Here the entire read (including the controlled actor) uses a delayed frame.
    delayed = (pulse.replace('Object.values(v.zones', 'Object.values(visible.view.zones')
               .replace('const pilot = a.hp > 0 ? a : ally;',
                        'const [hero, partner] = visible.frame.actors; const pilot = hero.hp > 0 ? hero : partner;')
               .replace('move:v.move, seen:elapsedTicks,', 'move:visible.view.move, seen:visible.tick,')
               .replace('elapsedTicks + Math.max(reaction, 44 - lag)',
                        'Math.max(elapsedTicks, visible.tick + 44 - lag)'))
    replace(pulse, 'const visible = screens[0];\nif (visible.tick + visible.delay <= elapsedTicks) {\n'+delayed+'\n}')
    replace('visualSamples,reaction,lag,bossId', 'visualSamples,reactionCurve,reaction:"per-cast",lag,bossId')
    return script
