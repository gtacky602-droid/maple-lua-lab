"""Exercise Ronova's lethal mechanics with delayed human input over fixed starts."""
from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess

from audit_ronova_verdicts import (
    advance, authority_hits, fixed_card, lane, move_specs, starts, view,
)

INPUT_TICKS = (0, 15, 30)
REACTION_TICKS = (15, 20, 24)
LETHAL_TICK = {"RN05": 132, "RN06": 708, "RN08": 840}


def walk(state, cast, actor, target, stop):
    while abs(actor.x-target)>13 and cast.t<stop and actor.hp>0:
        advance(state,left=actor.x>target,right=actor.x<target)
    return abs(actor.x-target)<=13 and actor.hp>0


def shadows(state, cast, actor, active_tick, deadline, delay):
    advance(state, active_tick-cast.t)
    appeared=view(state)
    assert appeared.goal==2 and len(appeared.shadows)+appeared.found==3
    positions=sorted((item.x for item in appeared.shadows.values() if item.y==lane["floor"]-24),
                     key=lambda x:abs(actor.x-x))
    needed=2-appeared.found
    if needed<=0:
        return cast.t
    assert len(positions)>=needed
    advance(state,delay)
    for point in positions[:needed]:
        if not walk(state,cast,actor,point,deadline-1):
            return None
    return cast.t if view(state).found>=2 else None


def trial(card, start, controlled, reaction, input_latency):
    state,cast,actor=fixed_card(card,start,controlled)
    delay=reaction+input_latency
    lethal=LETHAL_TICK[card]
    response=[]
    if card=="RN05":
        lock=move_specs[card]["lock_ticks"][0]
        advance(state,lock)
        assert "横へ" in view(state).hint
        mark=cast.mark
        applied=lock+delay
        advance(state,delay)
        response.append(dict(cueTick=lock,inputRequestedTick=lock+reaction,inputAppliedTick=applied))
        safe=cast.t if walk(state,cast,actor,mark+(58 if mark<480 else -58),lethal-1) else None
    elif card=="RN06":
        response.append(dict(cueTick=60,inputRequestedTick=60+reaction,inputAppliedTick=60+delay))
        safe=shadows(state,cast,actor,60,660,delay)
    else:
        response.append(dict(cueTick=252,inputRequestedTick=252+reaction,inputAppliedTick=252+delay))
        taken=shadows(state,cast,actor,252,612,delay)
        advance(state, max(0,612-cast.t))
        gate=view(state).gate
        response.append(dict(cueTick=612,inputRequestedTick=612+reaction,inputAppliedTick=612+delay,
                             collectedAtTick=taken,gateX=gate.x if gate else None))
        advance(state,delay)
        safe=cast.t if gate and walk(state,cast,actor,gate.x,lethal-1) else None
    if card=="RN06" and safe is not None:
        advance(state,132)
    else:
        advance(state,max(0,lethal+1-cast.t))
    strikes=authority_hits(state,cast)
    return dict(card=card,startX=start,controlled=controlled,reactionTicks=reaction,latencyTicks=input_latency,
                cues=response,safeAtTick=safe,lethalTick=lethal,remainingTicks=lethal-safe if safe is not None else None,
                lethalEvents=strikes,hpAfter=actor.hp,success=safe is not None and not strikes and actor.hp>0)


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--accept-misses",action="store_true")
    args=parser.parse_args()
    results=[trial(card,start,controller,reaction,latency)
             for card in LETHAL_TICK for controller in ("player","companion")
             for start in starts for latency in INPUT_TICKS for reaction in REACTION_TICKS]
    summary={}
    for card in LETHAL_TICK:
        summary[card]={}
        for latency in INPUT_TICKS:
            group=[row for row in results if row["card"]==card and row["latencyTicks"]==latency]
            successes=[row for row in group if row["success"]]
            summary[card][str(latency)]=dict(attempts=len(group),successful=len(successes),
                minimumRemainingTicks=min((row["remainingTicks"] for row in successes),default=None))
    metadata=dict(mode="extreme",ticksPerSecond=60,revision=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
                  cardLocks={card:move_specs[card]["lock_ticks"] for card in LETHAL_TICK},
                  inputLatencyTicks=INPUT_TICKS,reactionTicks=REACTION_TICKS,summary=summary,attempts=results)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(metadata,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print(json.dumps(summary))
    if not args.accept_misses and any(not row["success"] for row in results):
        raise SystemExit(1)


if __name__=="__main__":
    main()
