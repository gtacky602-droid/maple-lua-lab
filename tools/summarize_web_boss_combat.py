"""Summarize full-length browser trials, retaining unresolved outcomes and duplicate checks."""
import argparse
import copy
import collections
import json
import math
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "evidence/web-boss-combat"


def read_rows(path):
    for source in sorted(path.glob("*/attempts.ndjson")):
        if source.parent.name == "pipeline-check":
            continue
        with source.open(encoding="utf8") as stream:
            for line in stream:
                if line.endswith("\n"):
                    row=json.loads(line)
                    if "harnessHash" in row:
                        yield row, str(source.relative_to(path))


def scored(raw):
    # Earlier instrumented attempts continued after Apep's defense-failed screen.
    # The HUD gives the first observed failure tick but no HP snapshot for that moment.
    if raw["bossId"]!="boss-29080101" or raw["outcome"]!="timeout":
        return raw
    failed=next((tick for tick,move,phase in raw["phases"] if phase=="failed"),None)
    if failed is None:
        return raw
    row=copy.copy(raw)
    row.update(outcome="loss",elapsedTicks=failed,simulatedSeconds=failed/60,
               deathCause={"reason":"apep-heart-defense-failed"},
               outgoing={},outgoingHits={},censoredDamage=True)
    return row


def cell(row):
    return tuple(row[k] for k in ("bossId","skill","gear","party"))


def wilson(wins, n):
    if not n:
        return None
    p=wins/n
    z=1.96
    mid=(p+z*z/(2*n))/(1+z*z/n)
    half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return [round(max(0, mid-half),4),round(min(1,mid+half),4)]


def markdown(result):
    encounters=json.loads((ROOT/"content/encounters.json").read_text(encoding="utf8"))["encounters"]
    stygian=json.loads((ROOT/"content/stygian-encounters.json").read_text(encoding="utf8"))["encounters"]
    names={row["id"]:row["name"] for row in encounters+stygian}
    party="同段階装備アンバー" if result["partyLoadout"]=="matching-artifacts" else "加入時アンバー"
    table=["# ヘッドレスWeb戦闘の実測", "",
        "同行の条件は"+party+"。","",
        f"対象 {result['scopeCases']} 条件のうち {result['sampledCases']} 条件で計測した。固有試行は {result['trials']} 件。",
        "各欄は勝ち数／勝敗確定数、勝利時の中央値（秒）。未測定は「—」、測定済みで勝敗が確定しなかった条件は「保留」とした。", "",
        "| ボス | Lv | 普通・現行 ソロ | 普通・現行 同行 | 上級・対象装備 ソロ | 上級・対象装備 同行 | 測定条件数 |",
        "| --- | ---: | --- | --- | --- | --- | ---: |"]
    def entry(row):
        if not row["trials"]:
            return "—"
        outcomes=row["outcomes"]
        wins=outcomes.get("win",0); resolved=wins+outcomes.get("loss",0)
        if not resolved:
            return f"保留{row['trials']}"
        tail=f"、{row['winningMedianSeconds']:.1f}秒" if wins else ""
        if resolved<row["trials"]:
            tail+=f"、保留{row['trials']-resolved}"
        return f"{wins}/{resolved}{tail}"
    for boss,n in result["coverageByBoss"].items():
        cells=[r for r in result["cells"] if r["bossId"]==boss]
        lookup={(r["skill"],r["gear"],r["party"]):r for r in cells}
        ref=cells[0]
        top="advanced" if ref["kind"]=="stygian" else "current"
        values=[entry(lookup[(skill,gear,party)]) for skill,gear in (("regular","current"),("expert",top)) for party in ("solo","amber")]
        table.append("| "+" | ".join([names.get(boss,boss),str(ref["level"]),*values,f"{n}/18"])+" |")
    table += ["","上級・対象装備は週ボスで現行装備、幽境の極限で先行装備。3段階すべての腕前・装備と死因、技別DPSは [summary.json](summary.json) に収録。具体的な操作と装備の選び方は [README.md](README.md)。",
        "","アペプのオアシスの心が防衛失敗になった場合、その表示を最初に観測したコマで敗北とする。旧計測がその後も継続していた行は、当該時点のHP・技別ダメージを確定できないため、DPS計算から除外した。",""]
    return "\n".join(table)


def move_calibration(groups):
    result=[]
    for case,rows in groups.items():
        totals=collections.defaultdict(collections.Counter)
        appearances=collections.Counter()
        for row in rows:
            if row.get("censoredDamage"):
                continue
            for move,metric in row["moves"].items():
                totals[move].update(metric)
                appearances[move]+=1
        for move,amount in sorted(totals.items()):
            seconds=amount["ticks"]/60
            result.append(dict(bossId=case[0],skill=case[1],gear=case[2],party=case[3],move=move,
                observedAttempts=appearances[move],observedTicks=amount["ticks"],heroHits=amount["heroHits"],
                allyHits=amount["allyHits"],partyHitsReceived=amount["hurtCount"],partyDamageReceived=amount["hurtDamage"],
                heroDamage=amount["heroDamage"],allyDamage=amount["allyDamage"],
                incomingPerObservedMoveSecond=round(amount["hurtDamage"]/seconds,4) if seconds else None))
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--path",type=Path,default=DEFAULT)
    root=parser.parse_args().path
    groups=collections.defaultdict(list)
    sources=collections.Counter()
    duplicates=[];seen={};loadouts=set();policies=set()
    for row,src in read_rows(root):
        if row["party"]=="amber":
            loadouts.add("matching-artifacts" if 2 in row["setup"].get("equippedActors",[]) else "starter")
        policies.add(row.get("policy","baseline"))
        key=(*cell(row),row["build"],row["harnessHash"],row["seed"],row["maxTicks"])
        signature=(row["outcome"],row["elapsedTicks"],row["actorHp"],row["bossHp"],row["outgoing"])
        if key in seen:
            duplicates.append(dict(case=key[:4], seed=row["seed"], agrees=(seen[key]==signature)))
            continue
        seen[key]=signature
        groups[cell(row)].append(scored(row))
        sources[src]+=1
    output=[]
    for scope in json.loads((root/"scope.json").read_text(encoding="utf8")):
        rows=groups[cell(scope)]
        counts=collections.Counter(r["outcome"] for r in rows)
        wins=counts["win"]
        resolved=wins+counts["loss"]
        times=[r["simulatedSeconds"] for r in rows if r["outcome"]=="win"]
        seconds=sum(r["simulatedSeconds"] for r in rows)
        damage_seconds=sum(r["simulatedSeconds"] for r in rows if not r.get("censoredDamage"))
        damage=collections.Counter()
        hits=collections.Counter()
        for r in rows:
            damage.update(r["outgoing"])
            hits.update(r["outgoingHits"])
        rates={k:{"totalDamage":v,"hitCount":hits[k],"dpsOverDamageObservedSeconds":round(v/damage_seconds,4) if damage_seconds else None} for k,v in sorted(damage.items())}
        causes=collections.Counter()
        for r in rows:
            if r["outcome"]=="loss":
                cause=r["deathCause"] or {}
                causes[cause.get("observedMove") or cause.get("reason") or "unattributed"]+=1
        output.append(dict(**scope, trials=len(rows), outcomes=dict(counts), resolvedWinRate=wins/resolved if resolved else None,
            resolvedWilson95=wilson(wins,resolved), winFractionBoundsWithCensoring=[wins/len(rows),(wins+len(rows)-resolved)/len(rows)] if rows else None,
            winningMedianSeconds=round(statistics.median(times),3) if times else None,
            deathCauses=dict(causes),damageSecondsObserved=round(damage_seconds,3),secondsObserved=round(seconds,3),skillDamageByActorSkillTarget=rates))
    if len(loadouts)>1 or len(policies)>1:
        raise ValueError("Use separate roots for different party equipment or input policies.")
    result=dict(partyLoadout=next(iter(loadouts),"not-yet-observed"),policy=next(iter(policies),"not-yet-observed"),
        trialHistogram=dict(collections.Counter(row["trials"] for row in output)),scopeCases=len(output),sampledCases=sum(r["trials"]>0 for r in output),
        coverageByBoss={r["bossId"]:sum(c["trials"]>0 for c in output if c["bossId"]==r["bossId"]) for r in output},
        trials=len(seen), sourceCounts=dict(sources),duplicateChecks=duplicates,cells=output)
    destination=root/"summary.json"
    destination.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    (root/"move-calibration.json").write_text(json.dumps(move_calibration(groups),ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf8")
    (root/"RESULTS.md").write_text(markdown(result),encoding="utf8")
    print(f"{result['sampledCases']}/{len(output)} cells, {len(seen)} trials; {len(duplicates)} duplicate checks")


if __name__=="__main__":
    main()
