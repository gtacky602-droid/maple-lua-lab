"""Compare the packed straight thrust and its sweep control one battle tick at a time."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw

import audit_boss_reaction_routes as engine
from audit_packed_roar import load_engine
from audit_raiden_arm_inputs import setup
from check_signora_ground_art import rgba_foreground

SHADES = {
    'warning': ['#655389','#9475ba','#bca6df','#ded3f4'],
    'flash': ['#6928a4','#a14fe0','#d99fff','#fff6ff'],
    'remnant': ['#76568d','#9e77b9','#bb99d1','#dbc5ea'],
}
SAMPLES = (54,107,108,116,117,119,120)
# Count areas on the final fitted grid after the body and other foreground have overdrawn it.
MEASURE = """
function(runs,colors,left,right,top,bottom,scale)
 local pixels={0,0,0}
 if right<=left then return pixels end
 local a=left+(right-left)*.18
 local b=right-(right-left)*.18
 for _,r in ipairs(runs) do
  if colors[r[5]] then
   local y=math.max(0,math.min(bottom,r[2]+r[4])-math.max(top,r[2]))
   for i,interval in ipairs({{left,a},{a,b},{b,right}}) do
    local x=math.max(0,math.min(interval[2],r[1]+r[3])-math.max(interval[1],r[1]))
    pixels[i]=pixels[i]+x*y*scale*scale
   end
  end
 end
 return pixels
end
"""


def capture(gil, dest, key, start, revised):
    rb = gil.parent/'work'/gil.stem/'work/readback'
    container = gil.read_bytes()
    files = list(rb.glob('*.lua'))
    assert len(files)==57 and all(container.count(p.read_bytes())==1 for p in files)
    vm, ctx = load_engine(rb,rb)
    view = (rb/'MapleView.lua').read_text(encoding='utf8')
    marker = 'local workshop,workshopIndex=nil,1'
    assert view.count(marker)==1
    vm.execute(view.split(marker)[0]+'ctx.bindState=function(v)s=v end;ctx.fitForeground=fitForeground\nend')(ctx)
    engine.L, engine.C, engine.empty = vm,ctx.C,vm.table()
    s,w,_,actor = setup(ctx.C,key,start)
    ctx.bindState(s)
    cast = w.cast
    measure = vm.eval(MEASURE)
    colors = {phase:vm.table_from(dict.fromkeys(inks,True)) for phase,inks in SHADES.items()}
    records=[]
    windows = cast.move.windows[1]
    assert key!='WR11' or (windows[1],windows[2])==(108,120)
    for t in range(cast.move.total):
        if t:
            engine.step(s)
        assert cast.t==t,(t,cast.t)
        f=ctx.C.frame(s,'sprite','h64c32')
        warns=[[b[i] for i in ('lo','hi','y','h','starts')] for b in f.weeklyBoss.warnings.values()]
        state=[t,cast.dir,actor.x,actor.y,actor.hp,s.actors[2].hp,w.primary.hp,s.camera,warns]
        runs,width=ctx.fitForeground(f,5504)[:2]
        assert len(runs)<=5504
        rec={'state':state,'width':width,'rectangles':len(runs)}
        if key=='WR11':
            phase = 'warning' if t<108 else 'flash' if t<117 else 'remnant' if t<120 else 'clear'
            rec['phase']=phase
            if warns and t<120:
                lo,hi,y,h,_=warns[0]
                edges=[max(0,lo)-s.camera,min(960,hi)-s.camera,y-h,y+6]
                px=[round(v) for v in measure(runs,colors[phase],*edges,width/960).values()]
                if cast.dir<0: px.reverse()
                rec['visiblePxRootShaftTip']=px
                if revised:
                    # Portions of the root can be hidden by the boss. The distant tip
                    # and the shaft remain the actionable part of the cue.
                    assert px[1]>0 and px[2]>0,(key,start,t,phase,px)
            if t in SAMPLES:
                im=rgba_foreground(runs,width)
                crop=im.crop((0,325,960,498))
                crop.save(dest/f'{gil.stem}-{start}-{t}.png')
        records.append(rec)
    return records


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('before',type=Path)
    p.add_argument('after',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    dest=args.output
    dest.mkdir(parents=True,exist_ok=True)
    summary={}
    traces={}
    for key in ('WR11','WR11.sweep'):
        for start in (365,595):
            old=capture(args.before,dest,key,start,False)
            new=capture(args.after,dest,key,start,True)
            assert [r['state'] for r in old]==[r['state'] for r in new]
            if key.endswith('.sweep'):
                assert old==new
            name=f'{key}-{start}'
            traces[name]={'before':old,'after':new}
            phases={}
            for phase in SHADES:
                seen=[(r['state'][0],r['visiblePxRootShaftTip']) for r in new if r.get('phase')==phase and 'visiblePxRootShaftTip' in r]
                if seen:
                    phases[phase]={'ticks':[seen[0][0],seen[-1][0]],
                                  'minimumVisiblePixels':[min(row[1][i] for row in seen) for i in range(3)]}
            summary[name]={'frames':len(new),'hpChanges':[(r['state'][0],r['state'][4]) for i,r in enumerate(new) if i and r['state'][4]!=new[i-1]['state'][4]],
                           'minWidth':min(r['width'] for r in new),'maxForeground':max(r['rectangles'] for r in new),'phases':phases}
    packed=json.dumps(traces,separators=(',',':')).encode()
    (dest/'ticks.json.gz').write_bytes(gzip.compress(packed,mtime=0))
    summary['traceSHA256']=hashlib.sha256(packed).hexdigest()
    (dest/'paired.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    for start in (365,595):
        board=Image.new('RGB',(1120,120*5),'#202430')
        d=ImageDraw.Draw(board)
        for i,t in enumerate((107,108,116,119,120)):
            for j,gil in enumerate((args.before,args.after)):
                im=Image.open(dest/f'{gil.stem}-{start}-{t}.png').resize((560,101),Image.Resampling.NEAREST)
                x,y=j*560,i*120
                board.paste(im,(x,y+16),im)
                d.text((x+6,y),f'{gil.stem}   t={t}   x={start}',fill='white')
        board.save(dest/f'thrust-{start}.png')
    print(json.dumps(summary))


if __name__=='__main__':
    main()
