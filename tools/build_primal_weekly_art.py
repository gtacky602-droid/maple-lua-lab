"""Key the primal fire 12-pose sheet and compile every pose on one floor line and one scale.

The ChatGPT sheet is 4x3 cells of 362 px on a #FF00FF background, all poses facing left.
Every cell is cropped whole and pinned at the same cell point (PIVOT), so the coil bottom
and the source-pixel scale stay those of the sheet. The renderer draws each pose at
height*box[4]/ready.box[4], which keeps one source pixel the same size in every pose.

  python tools/build_primal_weekly_art.py --sheet "<sheet.png>"   # re-key, then compile
  python tools/build_primal_weekly_art.py                         # compile from the keyed source
"""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'primal-weekly-poses-source-v1.png'
AUDIT = ROOT/'evidence/primal-weekly-art-audit.json'
CELL = 362
# Cell point placed on the boss origin: x matches the coil of the earlier idle
# (best overlap of the lowest 36% of the silhouettes), y is the shared coil bottom.
PIVOT = (196, 334)
LEGACY_PER_SHEET_PX = .75  # the ready pose samples to 240 rows, as the earlier idle did
ACCENTS = ['#76dfd0', '#ce66f6', '#feb04d']
POSES = [('ready', '炎剣待機'), ('swing', '両肩の振り'), ('raise', '上段溜め'), ('thrust', '刺剣'),
         ('spread', '双剣展開'), ('cross', '二刀交差'), ('wings', '翼展開'), ('mist', '霧化'),
         ('join', '合剣'), ('swallow', '剣を呑む'), ('collapse', '崩落'), ('rise', '起上がり')]


def key_sheet(path):
    """Make #FF00FF transparent, then peel magenta-blended rims and stray specks."""
    rgb = np.asarray(Image.open(path).convert('RGB')).astype(int)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    distance = np.sqrt((r-255)**2 + g**2 + (b-255)**2)
    low = np.minimum(r, b)
    background = distance < 70
    spill = ((g < low-60) & (low > 120) & (distance < 200)) | ((g < 30) & (abs(r-b) < 45) & (low > 80))
    peeled = 0
    for _ in range(3):
        rim = ndimage.binary_dilation(background, structure=np.ones((3, 3))) & ~background & spill
        if not rim.any():
            break
        peeled += int(rim.sum())
        background |= rim
    labels, count = ndimage.label(~background, structure=np.ones((3, 3)))
    sizes = ndimage.sum(~background, labels, range(1, count+1))
    specks = np.isin(labels, [i+1 for i, size in enumerate(sizes) if size < 30])
    background |= specks
    edge = ndimage.binary_dilation(background, structure=np.ones((3, 3))) & ~background
    magenta_edge = edge & (((g < low-60) & (low > 120)) | ((g < 30) & (abs(r-b) < 45) & (low > 80)))
    alpha = np.where(background, 0, 255).astype(np.uint8)
    Image.fromarray(np.dstack([rgb.astype(np.uint8), alpha]), 'RGBA').save(ROOT/'assets'/SOURCE, optimize=True)
    return dict(sheetSha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(), size=list(rgb.shape[1::-1]),
                keyDistance=70, rimPixelsPeeled=peeled, speckComponents=int(sum(s < 30 for s in sizes)),
                speckPixels=int(specks.sum()), edgePixels=int(edge.sum()), magentaLikeEdgePixels=int(magenta_edge.sum()))


def measure(alpha, column, row):
    """Opaque extent of one cell in sheet pixels, with the coil band midpoint."""
    cell = alpha[row*CELL:(row+1)*CELL, column*CELL:(column+1)*CELL]
    ys, xs = np.nonzero(cell)
    top, bottom = int(ys.min()), int(ys.max())+1
    band = xs[ys >= bottom-max(2, round((bottom-top)*.035))]
    return dict(top=top, bottom=bottom, left=int(xs.min()), right=int(xs.max())+1,
                coilBandMid=float((band.min()+band.max()+1)/2))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--sheet', type=Path, help='ChatGPT sheet to key into assets/'+SOURCE)
    args = parser.parse_args()
    audit = json.loads(AUDIT.read_text('utf8')) if AUDIT.exists() else {}
    if args.sheet:
        audit['key'] = key_sheet(args.sheet)
    source = ROOT/'assets'/SOURCE
    audit['source'] = SOURCE
    audit['sha256'] = hashlib.sha256(source.read_bytes()).hexdigest()
    alpha = np.asarray(Image.open(source))[..., 3] >= 128
    audit.update(cell=CELL, pivot=list(PIVOT), legacyPerSheetPx=LEGACY_PER_SHEET_PX, poses={})
    for index, (pose, name) in enumerate(POSES):
        row, column = divmod(index, 4)
        extent = measure(alpha, column, row)
        height = round((PIVOT[1]-extent['top'])*LEGACY_PER_SHEET_PX)
        crop = [column*CELL, row*CELL, CELL, CELL]
        subprocess.run([sys.executable, str(ROOT/'compile_boss_assets.py'), '--source', SOURCE,
                        '--output', f'primal-weekly-{pose}-sprites-v1.json', '--height', str(height),
                        '--crop', *map(str, crop), '--pivot', *map(str, PIVOT),
                        *[arg for color in ACCENTS for arg in ('--accent-color', color)]],
                       cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        art = json.loads((ROOT/'assets'/f'primal-weekly-{pose}-sprites-v1.json').read_bytes())
        audit['poses'][pose] = dict(number=index+1, name=name, crop=crop, legacyHeight=height,
                                    box=art['box'], anchorX=art['anchorX'], extent=extent)
    AUDIT.write_text(json.dumps(audit, ensure_ascii=False, indent=2)+'\n', 'utf8')
    print(len(audit['poses']), 'poses', audit['sha256'])


if __name__ == '__main__':
    main()
