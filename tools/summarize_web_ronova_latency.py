"""Render the fixed input-queue matrix and optionally compare both runtime revisions."""
import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image,ImageDraw,ImageFont

def inspect(folder):
    protocol=json.loads((folder/"protocol.json").read_text(encoding="utf8"))
    trials=json.loads((folder/"trials.json").read_text(encoding="utf8"))
    key=lambda t:(t["startX"],t["queueTicks"],t["reactionTicks"])
    indexed={key(t):t for t in trials}
    assert len(indexed)==len(trials)==90
    return protocol,indexed


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("before",type=Path)
    ap.add_argument("--after",type=Path)
    ap.add_argument("--out",type=Path,required=True)
    args=ap.parse_args()
    groups=[("Before",args.before)]
    if args.after:
        groups.append(("After",args.after))
    args.out.mkdir(parents=True,exist_ok=True)
    datasets=[inspect(folder) for _,folder in groups]
    p0,index=datasets[0]
    if len(datasets)==2:
        assert datasets[1][0]["runnerHash"]==p0["runnerHash"]
        assert set(datasets[1][1])==set(index)
    starts=p0["startXs"]
    image=Image.new("RGB",(870,100+len(groups)*235),"#101b26")
    draw=ImageDraw.Draw(image)
    f=lambda size: ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf",size)
    title,body,small=f(27),f(18),f(14)
    draw.text((20,12),"RN05  |  Input delay and reaction time",font=title,fill="white")
    draw.text((20,50),"Number of surviving start positions per cell (0–3).  One tick = 1/60 s.",font=body,fill="#c2d1dd")
    summary={}
    for n,((label,folder),(protocol,rows)) in enumerate(zip(groups,datasets)):
        y=90+n*235
        counts={}
        draw.text((20,y),f"{label}    lock {protocol['lockTick']}  /  first lethal tick {protocol['activeWindow'][0]}",font=body,fill="white")
        for j,reaction in enumerate(protocol["reactionTicks"]):
            draw.text((209+j*62,y+36),str(reaction),font=small,fill="white")
        for i,lag in enumerate(protocol["queueTicks"]):
            yy=y+62+i*41
            draw.text((20,yy+4),f"Queue {lag} ticks",font=body,fill="white")
            counts[str(lag)]=[]
            for j,reaction in enumerate(protocol["reactionTicks"]):
                wins=sum(rows[start,lag,reaction]["survived"] for start in starts)
                counts[str(lag)].append(wins)
                xx=191+j*62
                draw.rectangle((xx,yy,xx+55,yy+33), fill=["#993f45","#ab633b","#788751","#277256"][wins])
                draw.text((xx+22,yy+3),str(wins),font=body,fill="white")
        draw.text((190,y+192),"Reaction after the visible lock (ticks)",font=small,fill="#c2d1dd")
        summary[label]=dict(folder=folder.name,lockTick=protocol["lockTick"],active=protocol["activeWindow"],
            survivingByQueueAndReaction=counts,totalSurvived=sum(x["survived"] for x in rows.values()),
            verifiedCases=len(rows),trialFileSha256=hashlib.sha256((folder/"trials.json").read_bytes()).hexdigest())
    if len(datasets)==2:
        new=datasets[1][1]
        summary["paired"]=dict(improved=sum(not t["survived"] and new[k]["survived"] for k,t in index.items()),
                              regressed=sum(t["survived"] and not new[k]["survived"] for k,t in index.items()))
    image.save(args.out/"rn05-latency.png")
    (args.out/"rn05-latency-summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
