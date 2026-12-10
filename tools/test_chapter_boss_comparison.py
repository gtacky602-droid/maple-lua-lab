import hashlib
import json
import argparse
from io import BytesIO
import base64
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright, expect

parser = argparse.ArgumentParser(description='Check the chapter comparison against the published Lua contact sheets.')
parser.add_argument('--url', default='http://127.0.0.1:8769')
parser.add_argument('--out', type=Path)
args = parser.parse_args()
repo = Path(__file__).resolve().parents[1]
temp = TemporaryDirectory()
dest = args.out or Path(temp.name)
dest.mkdir(parents=True, exist_ok=True)
base = args.url
def canvas_rgb(element):
    encoded = element.evaluate("node => node.toDataURL().split(',')[1]")
    return Image.open(BytesIO(base64.b64decode(encoded))).convert('RGB')

cases = {
    'canopy': ('canopy-regional-r476/comparison.png', [
        ('idle',1),('sporeWarning',2),('sporeRelease',3),('jump',4),('landing',0),('recover',5)]),
    'lantern': ('lantern-protected-r491/combat-poses.png', [
        ('idle',0),('fold',1),('swayLeft',2),('swayRight',3),('cracked',4),('settled',5)]),
}
rows = []
with sync_playwright() as worker:
    browser = worker.chromium.launch(channel='chrome', headless=True)
    page = browser.new_page(viewport={'width':1200,'height':900}, device_scale_factor=1)
    page.goto(base, wait_until='domcontentloaded')
    link = page.get_by_role('link',name='章ボスの軽量化を比較 →')
    expect(link).to_have_attribute('href','compare.html#chapter-boss-art')
    link.click()
    section = page.locator('#chapter-boss-art')
    ui = section.locator('.chapter-figures')
    slider = section.locator('input[type=range]')
    wipe = section.locator('[data-wipe]')
    for boss,(file,poses) in cases.items():
        section.locator('[name=chapterBoss]').select_option(boss)
        sheet = Image.open(repo/'evidence'/file).convert('RGB')
        for name,tile in poses:
            section.locator('[name=chapterPose]').select_option(name)
            expect(ui).to_be_visible()
            if boss == 'canopy':
                x,y,w,h = 0,tile*199+19,240,178
            else:
                x,y,w,h = (tile%2)*340,(tile//2)*202+23,170,177
            a,b = [sheet.crop((x+k*w,y,x+(k+1)*w,y+h)) for k in [0,1]]
            for key,expected in [('Home',b),('End',a)]:
                slider.focus()
                slider.press(key)
                assert not ImageChops.difference(expected,canvas_rgb(wipe)).getbbox(), (boss,name,key)
            slider.fill('50')
            left = int(w*.5+.5)
            half = b.copy()
            half.paste(a.crop((0,0,left,h)))
            assert not ImageChops.difference(half,canvas_rgb(wipe)).getbbox()
            actual_mask = canvas_rgb(section.locator('[data-delta]'))
            before, after, mask = a.tobytes(), b.tobytes(), actual_mask.tobytes()
            changed = 0
            for i in range(0, len(mask), 3):
                different = before[i:i+3] != after[i:i+3]
                assert mask[i:i+3] == (bytes((255,145,73)) if different else bytes((35,42,49)))
                changed += different
            caption = section.locator('[data-pixels]').inner_text()
            assert f'{changed:,} px' in caption
            rows.append(dict(boss=boss,pose=name,changedPixels=changed,dimensions=[w,h],
                             rectangles=section.get_by_role('status').inner_text(),
                             sheetSha256=hashlib.sha256((repo/'evidence'/file).read_bytes()).hexdigest()))
            if name in ('idle','cracked'): section.screenshot(path=dest/f'{boss}-{name}.png',timeout=20000)
    page.set_viewport_size({'width':375,'height':812})
    assert section.evaluate('node => node.getBoundingClientRect().right <= innerWidth')
    a,b=ui.locator('figure').all()
    assert a.bounding_box()['y']+a.bounding_box()['height'] <= b.bounding_box()['y']
    section.screenshot(path=dest/'mobile.png',timeout=20000)
    browser.close()
(dest/'checked.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
print('12 poses, 36 split views, all difference pixels, 375px layout; OK',flush=True)
