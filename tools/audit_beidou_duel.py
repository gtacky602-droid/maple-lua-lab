"""Test real controls after the locked attack cue in both difficulties, directions and arena edges."""
import argparse,gzip,json,sys
from pathlib import Path
from audit_packed_roar import load_engine
from runtime import runtime,native,ROOT
from experience import LEVELS

def duel(base=None):
    if base:
        vm,ctx=load_engine(base,base);core=ctx.C
    else:vm,core=runtime()
    exp=vm.table_from({k:LEVELS[n-1]['maple_reference_total_exp_to_reach'] for k,n in [('normal',30),('extreme',165)]})
    return vm,core,vm.execute((ROOT/'tools/audit_beidou_duel.lua').read_bytes())(core,exp)

def moves(mode):
    return ['baited','quiet','overhead','sweep']+(['wakeBait','wakeOver','feint'] if mode=='extreme' else [])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('--packed',type=Path)
    a=p.parse_args();vm,core,helper=duel(a.packed)
    rows=[]
    for mode in ['normal','extreme']:
        for key in moves(mode):
            for direction in [-1,1]:
                for edge in [False,True]:
                    for policy in ['idle','walk','jump','walkJump','dodge']:
                        for reaction,delay in ([(0,0)] if policy=='idle' else [(r,d) for r in [15,24] for d in [0,15,30]]):
                            rows.append(native(helper.route(mode,key,direction,edge,reaction,delay,policy)))
    a.out.write_bytes(gzip.compress(json.dumps(rows,separators=(',',':')).encode(),mtime=0))
    for mode in ['normal','extreme']:
        for key in moves(mode):
            group=[r for r in rows if r[0]==mode and r[1]==key]
            print(mode,key,group[0][7],{policy:sum(r[8]==r[9] for r in group if r[6]==policy) for policy in ['idle','walk','jump','walkJump','dodge']},flush=True)
