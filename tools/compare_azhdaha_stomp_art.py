"""Compare the recorded two-sided stage trace with actual Web collision intervals."""
import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path
from PIL import Image,ImageColor,ImageDraw

def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))

def main():
    parser=argparse.ArgumentParser()
    for arg in ['before','after','geometry','out']:parser.add_argument(arg,type=Path)
    a=parser.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    old=read(a.before/'combat.json.gz');new=read(a.after/'combat.json.gz')
    assert old==new
    web=json.loads(a.geometry.read_bytes())['casts']
    active={}
    for cast in web:
        assert cast['pass'] and not cast['failed_ticks']
        for row in cast['active_frames']:
            assert row['invisible_area_px']==row['visual_only_area_px']==0
        active[cast['move'],cast['facing']]={tick for window in cast['hit_periods'] for tick in range(window['start'],window['end']+1)}
    ticks=read(a.after/'frames.json.gz')
    assert all(len(row[3])==(6 if row[2] in active[row[0],row[1]] else 0) for row in ticks)
    for key,side,tick,tips,_,actual in ticks:
        for x,y,w,h,_ in tips:
            assert any(left<=x and top<=y and x+w<=left+width+.00001 and y+h<=top+height+.00001 for left,top,width,height in actual),(key,side,tick,x,y,actual)
    visible=read(a.after/'visibility.json.gz')
    assert len(visible)==sum(bool(row[3]) for row in ticks)
    for key,side,tick,pixels in visible:
        assert sum(pixels[:3])>0 and sum(pixels[3:])>0,(key,side,tick,pixels)
    costs={}
    for name,root in [('before',a.before),('after',a.after)]:
        rows=read(root/'costs.json.gz')
        assert len(rows)==len(new)
        costs[name]={}
        for move in ['WZ02','WZ04']:
            group=[row for row in rows if row[0][:4]==move]
            costs[name][move]={'widthHistogram':dict(Counter(row[3] for row in group)),'peakRectangles':max(row[4] for row in group)}
    assert all(set(sub['widthHistogram'])=={640} and sub['peakRectangles']<=5504 for sub in costs['after'].values())
    chosen=[('WZ02',72,'Foreleg lifts'),('WZ02',84,'Three stomps land'),('WZ02@2.pyro.electro',101,'Fire wave'),
            ('WZ02@2.hydro.cryo',101,'Water wave'),('WZ04.infused@3.pyro.electro',90,'Electro tail impact'),
            ('WZ04.infused@3.hydro.cryo',90,'Cryo tail impact')]
    board=Image.new('RGB',(780,len(chosen)*142),'#182331')
    pen=ImageDraw.Draw(board)
    for i,(key,tick,label) in enumerate(chosen):
        for j,root in enumerate([a.before,a.after]):
            im=Image.open(root/f'{key}--1-{tick}.png').convert('RGB')
            box=(100,302,490,420+86) if i<2 else (250,368,640,487) if i<4 else (485,368,875,487)
            crop=im.crop(box);crop.thumbnail((390,119))
            pos=(390*j,i*142);board.paste(crop,(pos[0],pos[1]+21))
            pen.text((pos[0]+4,pos[1]+4),f'{"Before" if j==0 else "After"} | {label} | t={tick}',fill='white')
    board.save(a.out/'stomp-comparison.png')
    detail=Image.new('RGB',(4*156,119),'#182331')
    caption=ImageDraw.Draw(detail)
    tip_colors={}
    for i,(key,tick,label) in enumerate(chosen[2:]):
        trace=next(row for row in ticks if row[:3]==[key,-1,tick])
        edge=trace[3][-3:]
        x=min(r[0] for r in edge); y=min(r[1] for r in edge)
        im=Image.open(a.after/f'{key}--1-{tick}.png')
        crop=im.crop((int(x)-10,int(y)-3,int(x)+38,int(y)+27))
        counts=Counter(crop.get_flattened_data())
        tip_colors[key]={c:counts[ImageColor.getrgb(c)] for *_,c in edge}
        assert sum(v>0 for v in tip_colors[key].values())>=2
        piece=crop.resize((144,90),Image.Resampling.NEAREST)
        detail.paste(piece,(i*156+6,23));caption.text((i*156+6,5),label,fill='white')
    detail.save(a.out/'element-tips.png')
    def toe(tick):
        image=Image.open(a.after/f'WZ02--1-{tick}.png')
        return max(y for y in range(399,479) for x in range(215,276) if image.getpixel((x,y))!=image.getpixel((8,420)))
    result={'frames':len(new),'webGeometryCases':len(web),'changedCombatFrames':0,'tipMismatchFrames':0,
            'tipActiveFrames':sum(bool(row[3]) for row in ticks),'maxTipRectangles':6,'floor':sorted({r[5] for r in new}),
            'bothEndsVisibleFrames':len(visible),'cost':costs,'tipColorPixelsInRightDetail':tip_colors,'forefootBottomY':{t:toe(t) for t in [50,72,83,84]},'combatHash':hashlib.sha256((a.after/'combat.json.gz').read_bytes()).hexdigest()}
    (a.out/'comparison.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(result)
if __name__=='__main__':main()

