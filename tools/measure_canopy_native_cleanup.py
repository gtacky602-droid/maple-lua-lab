"""Measure a frozen Canopy frame with the R450 Lua renderer, without game input."""
import argparse
from pathlib import Path
import json
import sys
from unittest.mock import patch

import numpy as np
from PIL import Image,ImageDraw
from skimage.color import deltaE_ciede2000,rgb2lab

def startup(gil, patched=None):
    sys.path.insert(0,str(gil.parent.parent/'maple-native-r393-companion-ai'))
    import verify_readback as harness
    harness.GIL=gil;harness.ROOT=gil.parent/'work'/gil.stem
    driver=harness.OLD_HARNESS/'verify.py'
    read=Path.read_text
    def with_signals(file,*a,**kw):
        source=read(file,*a,**kw)
        if file==driver:
            anchor='ctx=lua.eval('
            assert source.count(anchor)==1
            stub='archiveHooks={};function script:RegisterServerSignalHandler(n,h) archiveHooks[n]=h end;function script:UnregisterServerSignalHandler() end;function game.ServerSignal() local m={} function m:AddInt() end function m:AddIntList() end function m:AddString() end function m:SendSignal() end return m end;'
            source=source.replace(anchor,'lua.execute('+repr(stub)+')\n'+anchor)
            if patched is not None:
                line='    lua.execute(code)(ctx)'
                assert source.count(line)==1
                source=source.replace(line,"    if m=='MapleArt023':code=Path("+repr(str(patched.resolve()))+").read_bytes()\n"+line)
        return source
    with patch.object(Path,'read_text',with_signals):
        ctx,lua=harness.load()
    lua.execute("archiveHooks.Maple_ArchiveLoaded('',{0,0})")
    for i in range(5):ctx.update(.12)
    s=ctx.state()[0]
    assert s.rectAuditCase=='Canopy'
    return ctx,lua,s

def to_image(runs,width):
    height=width*9//16
    data=np.zeros((height,width,4),np.uint8)
    palette={}
    for i in range(1,len(runs)+1):
        r=runs[i];x,y,w,h=[r[j] for j in range(1,5)]
        x0,y0=round(x*width/960),round(y*height/540)
        x1,y1=round((x+w)*width/960),round((y+h)*height/540)
        if x1>x0 and y1>y0:
            color=r[5]
            if color not in palette:
                channels=bytes.fromhex(color[1:])
                if len(channels) not in (3,4):
                    raise ValueError(f"Unexpected foreground color {color!r}")
                palette[color]=tuple(channels) if len(channels)==4 else (*channels,255)
            data[max(0,y0):min(height,y1),max(0,x0):min(width,x1)]=palette[color]
    return Image.fromarray(data).resize((960,540),Image.Resampling.NEAREST)

def capture(gil,asset):
    ctx,lua,s=startup(gil)
    if asset:
        source=json.loads(asset.read_text(encoding='utf8'))
        p=source['poses']['idle']
        grid=p['profiles']['h48c32']
        art=ctx.C.canopySheetArt.idle
        assert art.anchorX==p['anchorX'] and grid['width']==art.profiles.h48c32.width and grid['height']==art.profiles.h48c32.height
        art.profiles.h48c32=lua.table_from(grid,recursive=True)
    f=ctx.C.frame(s,'sprite','h64c32')
    body=s.rectAuditBody
    assert body.pose=='idle' and body.quality=='h48c32'
    # Clear the width cache by alternating budgets, then use the real 5504 limit.
    ctx.fitForeground(f,5503)
    fitted,width=ctx.fitForeground(f,5504)
    at640=ctx.raster(f,640,360)
    at624=ctx.raster(f,624,351)
    result={'rawBody':body.count,'fitWidth':width,'fitForeground':len(fitted),'headroom':5504-len(fitted),
            'fixed640':len(at640),'fixed624':len(at624),'camera':s.camera,'simTime':s.t}
    return result,to_image(fitted,width),to_image(at624,624)

def metrics(ref,new,crop):
    a,b=np.array(ref.crop(crop)),np.array(new.crop(crop))
    valid=(a[:,:,3]>0)&(b[:,:,3]>0)
    allp=(a[:,:,3]>0)|(b[:,:,3]>0)
    delta=deltaE_ciede2000(rgb2lab(a[:,:,:3]),rgb2lab(b[:,:,:3]))
    return {'differentPixels':int(np.any(a!=b,axis=2).sum()),'cropPixels':int(allp.size),
            'foregroundIou':round(float(valid.sum()/allp.sum()),5),'medianDeltaE':round(float(np.median(delta[valid])),3),
            'p95DeltaE':round(float(np.percentile(delta[valid],95)),3)}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('gil',type=Path);p.add_argument('out',type=Path);p.add_argument('candidates',type=Path,nargs='+');a=p.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    crop=(515,305,815,510)
    report={}
    ref,base,base624=capture(a.gil.resolve(),None)
    assert ref['rawBody']==4754 and ref['fitForeground']==5471 and ref['fitWidth']==624,ref
    report['baseline']=ref
    pictures=[('baseline',base)]
    for asset in a.candidates:
        stats,image,image624=capture(a.gil.resolve(),asset)
        stats['fixed624Crop']=metrics(base624,image624,crop)
        stats['adaptiveCrop']=metrics(base,image,crop)
        report[asset.stem]=stats
        pictures.append((asset.stem,image))
    board=Image.new('RGB',(300*min(3,len(pictures)),240*((len(pictures)+2)//3)),'#1b2532')
    for i,(name,im) in enumerate(pictures):
        tile=im.crop(crop);x=(i%3)*300;y=(i//3)*240
        board.paste(tile,(x,y+25),tile)
        stat=report[name]
        ImageDraw.Draw(board).text((x+5,y+5),f"{name}   FG {stat['fitForeground']} @ {stat['fitWidth']}",fill='white')
    board.save(a.out/'native-crops.png')
    (a.out/'native-counts.json').write_text(json.dumps({'crop':crop,'scenes':report},indent=2)+'\n',encoding='utf8')
    for key,r in report.items():print(key,r['rawBody'],r['fitForeground'],r['fitWidth'],r['fixed640'])
