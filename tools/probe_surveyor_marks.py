"""Observe the frozen Web controller without changing its normal inputs."""
import argparse
import runpy
import sys
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

p=argparse.ArgumentParser()
p.add_argument("--game-root",type=Path,required=True)
args, rest=p.parse_known_args()
src=args.game_root/"tools"
with TemporaryDirectory() as tmp:
    folder=Path(tmp)
    runner="measure_p2_boss_web.py"
    frozen="37dd35fd0c45cc352426ae9fc2fd3c92d741308a"
    subprocess.run(["git","diff","--exit-code",frozen,"--","*.lua","content","*.py",
                    ":(exclude)tools/**"],cwd=args.game_root,check=True,stdout=subprocess.DEVNULL)
    code=(src/runner).read_text(encoding="utf8")
    anchor=f'assert BUILD == "{frozen}"'
    assert code.count(anchor)==1
    head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=args.game_root,text=True).strip()
    (folder/runner).write_text(code.replace(anchor,f'assert BUILD == "{head}"'),encoding="utf8")
    text=(src/"web_boss_driver.js").read_text(encoding="utf-8-sig")
    before="      if(e.kind===\"hurt\"){"
    assert text.count(before)==1
    text=text.replace(before, """      if (e.kind.startsWith("surveyor_")) {
        mechanicInputs.push({kind:e.kind,t:e.t,actor:e.actor,move:current,
          active:f.active, x:f.actors.map(a=>a.x),marks:v.marks, hp:f.actors.map(a=>a.hp)});
      }
"""+before)
    (folder/"web_boss_driver.js").write_text(text,encoding="utf8")
    sys.path[:0]=[str(src),str(args.game_root)]
    sys.argv=[runner,"--game-root",str(args.game_root),*rest]
    runpy.run_path(str(folder/runner),run_name="__main__")
