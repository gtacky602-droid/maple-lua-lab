"""Compare the shipped and two 1,200-rectangle poses on the sea cave's native backdrop."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_erosion
from skimage.color import deltaE_ciede2000, rgb2lab

from audit_chapter_h48_zoom import isolated
from measure_canopy_native_cleanup import startup

ROOT = Path(__file__).resolve().parents[1]
BACKGROUND = ROOT / 'assets/inazuma-sea-cave-native-preview-v1.png'
POSES = ('idle', 'fold', 'swayLeft', 'swayRight', 'cracked', 'settled')
VARIANTS = ('BASE', 'LAMP', 'HALO')
LABELS = ('Shipped', '1,200 rects', '1,200 rects + 2px guard')
# Feet in the 960x540 backdrop. These placements sample a shadow and the warm light shaft.
POSITIONS = {'shadow': (220, 331), 'light': (665, 335)}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def renderer(stage, project, directory, record, package):
    assert sha(package.read_bytes()) == record['sha256']
    assert record['readbackCount'] == 57 and record['loadTier'] == 'high'
    module = project / 'milimiliastra/projects/local-runtime-read-api-r6/workspace/upstream/miliastra-mcp/src/scene-save.mjs'
    read = """import {pathToFileURL} from 'node:url';
const [api, file] = process.argv.slice(1);
const scene = await import(pathToFileURL(api));
const scripts = scene.listClientScripts({mapPath:file,includeSource:true}).scripts;
if(scripts.length!==57 || scene.getLevelSettings({mapPath:file}).loadTier!=='high') process.exit(1);
process.stdout.write(scripts.find(s=>s.name==='MapleArt023').source);"""
    content = subprocess.run(['node','--input-type=module','-e',read,str(module),str(package)],
                             check=True, stdout=subprocess.PIPE).stdout
    assert sha(content) == record['luaSha256']
    patched = directory / (record['name'] + '.lua')
    patched.write_bytes(content)
    ctx, lua, _ = startup(stage, patched)
    return ctx, lua


def board_for_pose(images, background, key):
    # isolated() uses the actual packed sprite transform. This crop moves its occupied
    # pixels as a unit so that candidates have exactly the same contact point.
    bounds = [im.getbbox() for im in images]
    assert bounds[0] and bounds[1:] == bounds[:1] * 2
    sprites = [im.crop(bounds[0]) for im in images]
    mask = np.asarray(sprites[0])[:, :, 3] > 0
    assert all(np.array_equal(mask, np.asarray(im)[:, :, 3] > 0) for im in sprites)
    edge = mask & ~binary_erosion(mask, structure=np.ones((3,3)))
    w, h = sprites[0].size
    sheet = Image.new('RGB', (3*240, 2*192), '#20232c')
    labels = ImageDraw.Draw(sheet)
    results = {}
    for j, (light, (cx, foot)) in enumerate(POSITIONS.items()):
        left, top = cx - w//2, foot - h
        unlit = np.asarray(background.crop((left,top,left+w,foot)))
        backdrop_lab = rgb2lab(unlit[:,:,:3])[edge]
        row = []
        original_distance = None
        for i, sprite in enumerate(sprites):
            # Compare the silhouette edge to the uncovered backdrop at the same coordinate.
            body = rgb2lab(np.asarray(sprite)[:,:,:3])[edge]
            distance = deltaE_ciede2000(body, backdrop_lab)
            if original_distance is None:
                original_distance = distance
            contrast_change = distance - original_distance
            canvas = background.crop((cx-120,foot-150,cx+120,foot+20))
            canvas.alpha_composite(sprite, (120-w//2,150-h))
            sheet.paste(canvas.convert('RGB'), (i*240,j*192+22))
            labels.text((i*240+4,j*192+5), f'{key} / {light} / {LABELS[i]}', fill='white')
            row.append({'edgePixels':len(distance), 'edgeBackgroundDeltaEP10':round(float(np.percentile(distance,10)),3),
                        'edgeBackgroundDeltaEMedian':round(float(np.median(distance)),3),
                        'edgePixelsWithLowerContrast':int(np.count_nonzero(contrast_change < -0.001)),
                        'maxAbsoluteEdgeContrastChange':round(float(np.max(np.abs(contrast_change))),3)})
        results[light] = row
    return sheet,results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path)
    parser.add_argument('packages', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    proof = json.loads((args.packages/'comparison.json').read_bytes())
    stage = args.project / 'outputs/maple-native-r454-canopy-protected' / proof['base']
    assert sha(stage.read_bytes()) == proof['baseSha256']
    inputs = {v['name'].removeprefix('H48_COMPARE_'): v for v in proof['variants']}
    bg = Image.open(BACKGROUND).convert('RGBA').resize((960,540),Image.Resampling.NEAREST)
    report = {'background':BACKGROUND.name,'backgroundSha256':sha(BACKGROUND.read_bytes()),
              'footPositions':POSITIONS,'renderWidth':640,'stageSha256':proof['baseSha256'],
              'variants':[inputs[k]['sha256'] for k in VARIANTS],'poses':{},'nativeSolo':False}
    with tempfile.TemporaryDirectory() as td:
        engines = [renderer(stage,args.project,Path(td),inputs[k],args.packages/(inputs[k]['name']+'.gil'))
                   for k in VARIANTS]
        sheets=[]
        for key in POSES:
            images=[]
            for ctx,lua in engines:
                art=ctx.C.lanternSheetArt[key]
                images.append(isolated(ctx,lua,art,art.profiles.h48c32,'lantern',1.4,False,640))
            sheet,report['poses'][key] = board_for_pose(images,bg,key)
            sheets.append(sheet)
        # The source sheets are poses. The preview advances through labeled comparisons.
        sheets[0].save(args.out/'lantern-cave-poses.webp', lossless=True, save_all=True,
                       append_images=sheets[1:], duration=1200, loop=0, method=5)
        gallery = Image.new('RGB',(720,384*2))
        for i in range(2): gallery.paste(sheets[(0,4)[i]],(0,i*384))
        gallery.save(args.out/'lantern-cave-idle-final.png')
    (args.out/'cave-pose-results.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
