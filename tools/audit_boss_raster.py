"""Compare boss poses on the same display grid and report run-count and color deltas."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from PIL import Image, ImageDraw
import numpy as np
from skimage.color import deltaE_ciede2000, rgb2lab

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from packed_poses import bitmap_grid

LIMITS = {
    "legacy": dict(iou=1, anchor=0, ground=0, median=0, p95=0, rectangles=None),
    "h48c32": dict(iou=.96, anchor=1, ground=1, median=3.5, p95=9, rectangles=1200),
    "h32c16": dict(iou=.93, anchor=1, ground=1, median=5, p95=12, rectangles=600),
}


def profiles(pose):
    return pose.get("profiles") or pose["profile"]


def runs(profile):
    if "runs" in profile:
        return profile["runs"]
    return bitmap_grid(profile["width"], profile["height"], profile["colors"], profile["data"])["runs"]


def render(item, rectangles):
    width, height = item["width"], item["height"]
    canvas = np.zeros((height, width, 4), dtype=np.uint8)
    for x, y, w, h, shade in rectangles:
        if not (0 <= x < x+w <= width and 0 <= y < y+h <= height
                and re.fullmatch(r"#[0-9a-fA-F]{6}", shade)):
            raise ValueError(f"Invalid opaque rectangle {(x,y,w,h,shade)} in {width}×{height}")
        canvas[y:y+h,x:x+w,:] = (*bytes.fromhex(shade[1:]), 255)
    return canvas


def compare(baseline_pose, candidate_pose, name):
    baseline_profile = profiles(baseline_pose)[name]
    candidate_profile = profiles(candidate_pose)[name]
    original_runs, improved_runs = runs(baseline_profile), runs(candidate_profile)
    original = render(baseline_profile, original_runs)
    candidate = render(candidate_profile, improved_runs)
    width, height = baseline_pose["box"][2:]
    candidate_width, candidate_height = candidate_pose["box"][2:]
    anchor_error = abs(baseline_pose["anchorX"]*width-candidate_pose["anchorX"]*candidate_width)
    ref, new = [np.asarray(Image.fromarray(art).resize((width,height),Image.Resampling.NEAREST))
                for art in (original,candidate)]
    mask_ref, mask_new = ref[:,:,3]>0, new[:,:,3]>0
    overlap = mask_ref & mask_new
    union = mask_ref | mask_new

    def foot(image, display_height):
        rows = np.flatnonzero(np.any(image[:,:,3]>0,axis=1))
        return display_height * ((int(rows[-1])+1)/len(image)-1) if len(rows) else None

    foot_before, foot_after = foot(original,height), foot(candidate,candidate_height)
    ground_error = abs(foot_before-foot_after) if foot_before is not None and foot_after is not None else None
    lab_ref, lab_new = [rgb2lab(pixels[:,:,:3]) for pixels in (ref,new)]
    color_delta = deltaE_ciede2000(lab_ref[overlap],lab_new[overlap])
    median, p95 = ([round(float(q),4) for q in np.percentile(color_delta,[50,95])]
                    if color_delta.size else (None,None))
    view_delta = np.any(ref!=new,axis=-1)
    changed = int(np.count_nonzero(view_delta&union))
    data = dict(maskIou=round(float(overlap.sum()/union.sum()),6) if union.any() else 0,
                anchorErrorPx=round(anchor_error,4),groundErrorPx=round(ground_error,4) if ground_error is not None else None,
                deltaEMedian=median,deltaEP95=p95,changedCanvasPixels=changed,rectanglesBefore=len(original_runs),
                rectanglesAfter=len(improved_runs))
    expected = LIMITS[name]
    tests = {
        "outline": data["maskIou"] >= expected["iou"],
        "anchor": anchor_error <= expected["anchor"],
        "ground": ground_error is not None and ground_error <= expected["ground"],
        "color": median is not None and median <= expected["median"] and p95 <= expected["p95"],
        "rectangles": expected["rectangles"] is None or len(improved_runs) <= expected["rectangles"],
    }
    tests["size"] = (width,height)==(candidate_width,candidate_height)
    tests["countRegression"] = len(improved_runs) <= len(original_runs)
    data["checks"] = tests
    diff = np.zeros_like(ref)
    diff[mask_ref & ~mask_new] = (255,88,78,255)
    diff[mask_new & ~mask_ref] = (94,220,123,255)
    diff[overlap & view_delta] = (221,96,237,255)
    return data,(ref,new,diff)


def artifact(path):
    if path is None:
        return None
    return {"file":path.name,"bytes":path.stat().st_size,"sha256":sha256(path.read_bytes()).hexdigest()}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--baseline",type=Path,required=True)
    parser.add_argument("--candidate",type=Path)
    parser.add_argument("--baseline-gil",type=Path)
    parser.add_argument("--candidate-gil",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--require-budget",action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    baseline = json.loads(args.baseline.read_bytes())["poses"]
    candidate = json.loads((args.candidate or args.baseline).read_bytes())["poses"]
    if set(baseline)!=set(candidate):
        raise ValueError("The comparison requires the same named poses.")
    records = {}
    grid = Image.new("RGB",(5*181, len(baseline)*len(LIMITS)*96),'#222833')
    labels = ImageDraw.Draw(grid)
    row = 0
    for pose, original in baseline.items():
        for name in LIMITS:
            if name not in profiles(original):
                continue
            data, panels = compare(original,candidate[pose],name)
            records[f"{pose}/{name}"] = data
            report = f"{pose} {name}  {data['rectanglesBefore']} → {data['rectanglesAfter']}  IoU {data['maskIou']}"
            labels.text((5,row*96+6),report,fill='white')
            for column, image in enumerate(panels):
                sprite = Image.fromarray(image)
                sprite.thumbnail((174,74),Image.Resampling.NEAREST)
                grid.paste(sprite,(375+column*177,row*96+16),sprite)
            row += 1
    grid = grid.crop((0,0,grid.width,row*96))
    grid.save(args.output/"comparison.png")
    failures = {key:[check for check, passed in row["checks"].items() if not passed]
                for key,row in records.items() if not all(row["checks"].values())}
    evidence = dict(
        source=artifact(args.baseline),candidate=artifact(args.candidate or args.baseline),
        baselineGil=artifact(args.baseline_gil),candidateGil=artifact(args.candidate_gil),
        limits=LIMITS,poses=records,failures=failures,
        comparison={"image":"comparison.png","columns":["baseline","candidate","pixel differences"],
                    "colors":{"red":"missing","green":"extra","magenta":"color changed"}},
    )
    (args.output/"metrics.json").write_text(json.dumps(evidence,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    consequential = [check for row in failures.values() for check in row
                     if args.require_budget or check!="rectangles"]
    print(f"{len(records)} poses/profiles, {len(failures)} above one or more thresholds, {len(consequential)} required checks failed.")
    if consequential:
        sys.exit(1)


if __name__ == "__main__":
    main()
