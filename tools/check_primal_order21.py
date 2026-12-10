"""Compare a current GIL against the two saved R466 WG02 replays."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from test_primal_four_orb_pose import replay

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gil", type=Path)
    parser.add_argument("sheet", type=Path)
    args = parser.parse_args()
    out = ROOT / "evidence/primal-order21"
    baseline = json.loads((ROOT / "evidence/native-primal-wings-r466.json").read_bytes())
    result = dict(stage=args.gil.stem, sha256=hashlib.sha256(args.gil.read_bytes()).hexdigest(),
                  referenceSheet=args.sheet.name, referenceSHA256=hashlib.sha256(args.sheet.read_bytes()).hexdigest(), routes={})
    sheet = Image.open(args.sheet).convert("RGB")
    sheet.thumbnail((520,335), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB",(1280,335+408),"#1b1d26")
    canvas.paste(sheet,((1280-sheet.width)//2,0))
    board = Image.new("RGB",(1280,408),"#1b1d26")
    with tempfile.TemporaryDirectory() as target:
        folder = Path(target)
        view = args.gil.parent / "work" / args.gil.stem / "work/readback/MapleView.lua"
        (folder / "MapleView.lua").write_bytes(view.read_bytes())
        for row,route in enumerate(("hold","hit")):
            observed = replay(args.gil,folder,board,row,"WG02",inside=(route=="hit"))
            observed = json.loads(json.dumps(observed))
            prior = baseline["routes"]["wg02-r466-"+route]["candidate"]
            same = {k:observed[k]==prior[k] for k in ("hp","snapshot","minimumHorizontalGapAt640","partCounts","last","nonWingTrace")}
            assert all(same.values()), (route,same)
            result["routes"][route] = dict(observed=observed, matchesR466=same)
    canvas.paste(board,(0,335))
    canvas.save(out/"comparison.png")
    (out/"comparison.json").write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf8")

if __name__ == "__main__":
    main()
