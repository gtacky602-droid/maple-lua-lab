"""Render all contact frames and warning starts from genuine Knave arena states."""
import argparse
import json
import tempfile
from pathlib import Path
from PIL import Image,ImageDraw
from experience import LEVELS
from test_weekly_composed_tiles import instrument,pixels

def run(gil,stage,rows,canvas,row):
    ctx,lua,tmp=instrument(gil.resolve(),stage.resolve());C=ctx.C;empty=lua.table()
    result={}
    for column,(key,variant,at) in enumerate([('WK03','normal',100),('WK10','cross',120),('WK18','normal',330)]):
        s=C.new(12);C.action(s,'story_start');C.grantExp(s,LEVELS[87]['maple_reference_total_exp_to_reach'],'quest');C.enterStoryNode(s,'fontaine-hub');C.enterStoryNode(s,'knave-crimson-court')
        w,spec=C.currentWeeklyBoss(s);w.form=2 if key=='WK18' else 1
        if variant=='cross':w.glyph='cross'
        order=spec.first if w.form==1 else spec.second
        if key not in order.values():w.form=2;order=spec.second
        w.index=list(order.values()).index(key)+1;w.rest,w.lastDeclaration=0,w.clock
        a=s.actors[1];s.actors[2].hp=0;a.x=w.primary.x-90;a.y=480;a.ground=True;a.inv=0
        C.step(s,1/60,empty);c=w.cast;assert c.key==key
        if variant=='cross':assert c.variant=='cross'
        case=rows[f'{key}-{variant}-L'];sample={v[0] for v in case['activeFrames']}|{v[0] for v in case['warnings']}
        picture=next(v[0] for v in case['activeFrames'] if v[0]>=at)
        peak=[0,0];widths=[];hp=[]
        for t in range(c.move.total):
            if t:C.step(s,1/60,empty)
            assert c.t==t
            if not hp or hp[-1][1]!=a.hp:hp.append([t,a.hp])
            if t not in sample:continue
            f=C.frame(s,'sprite','h64c32');final,width=ctx.fitForeground(f,5504)
            widths.append(width);count=len(ctx.raster(f,640,360)) if width!=640 else len(final)
            if count>peak[1]:peak=[t,count]
            if t==picture:
                canvas.paste(pixels(final,width).resize((320,180),Image.Resampling.NEAREST),(320*column,204*row+20))
                ImageDraw.Draw(canvas).text((320*column+5,204*row+4),f'{[gil.stem,"Knave candidate"][row]}  {key} {t}  width {width}')
        result[key]={'minWidth':min(widths),'peak640':peak,'samples':len(sample),'hp':hp}
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('gil',type=Path);p.add_argument('stage',type=Path);p.add_argument('audit',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    cases=json.loads(a.audit.read_bytes())['cases'];canvas=Image.new('RGB',(960,408))
    with tempfile.TemporaryDirectory() as td:
        base=Path(td);(base/'MapleView.lua').write_bytes((a.stage/'MapleView.lua').read_bytes())
        results={label:run(a.gil,path,cases,canvas,row) for row,(label,path) in enumerate([('baseline',base),('candidate',a.stage)])}
    assert all(v['hp']==results['baseline'][k]['hp'] for k,v in results['candidate'].items())
    a.out.write_text(json.dumps(results,indent=2)+'\n',encoding='utf8');canvas.save(a.out.with_suffix('.png'))
