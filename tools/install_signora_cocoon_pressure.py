"""Copy the shared cocoon pressure geometry and cue into the packed Signora controller."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def install(source, authored=None):
    authored = authored or (ROOT / 'weekly-signora.lua').read_text(encoding='utf8')
    helpers = authored[authored.index(' local function pressureCenter('):authored.index(' local function standing(')]
    marker = 'modules["weekly-signora"]=function()'
    start = source.index(marker)
    end = source.index('modules["', start + len(marker))
    section = source[start:end]
    replacements = [
        ('local function ae(a,af)', helpers+'local function ae(a,af)'),
        ('local x=a and a.x<spec.center and 383 or 577', 'local x=pressureCenter(a,spec.center)'),
        ('aV(p.x,31,spec.floorY,99)', 'pressureBounds(p.x,spec.floorY)'),
        ("if seal.pressure then J(seal.pressure.x-31,spec.floorY-6,62,6,'#ffe8ae')end",
         'drawSealPressure(J,P(s),spec,seal,w.stageTick)'),
    ]
    for old, new in replacements:
        if section.count(old) != 1:
            raise ValueError('Missing or ambiguous Signora cue: '+old)
        section = section.replace(old,new)
    return source[:start] + section + source[end:]


if __name__ == '__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    with args.output.open('x',encoding='utf8',newline='\n') as f:
        f.write(install(args.source.read_text(encoding='utf8')))
