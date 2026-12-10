"""Offline, exact-colour rectangle decomposition for fully opaque sprite runs."""
from collections import Counter, defaultdict
import re

RGB = re.compile(r'#[0-9a-fA-F]{6}\Z')

def rasterize(width, height, runs):
    pixels = [None] * (width * height)
    for x, y, w, h, color in runs:
        if not RGB.fullmatch(color):
            raise ValueError(f'expected opaque #rrggbb, got {color!r}')
        if w < 1 or h < 1 or x < 0 or y < 0 or x+w > width or y+h > height:
            raise ValueError('rectangle outside sprite')
        for row in range(y, y+h):
            start = row*width+x
            pixels[start:start+w] = [color]*w
    return pixels

def components(points):
    points = set(points)
    while points:
        first = points.pop()
        group, todo = {first}, [first]
        while todo:
            x,y = todo.pop()
            for near in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                if near in points:
                    points.remove(near)
                    group.add(near)
                    todo.append(near)
        yield group

def largest(group):
    """Largest solid rectangle by histogram; prefer square shapes on ties."""
    left = min(x for x,y in group)
    right = max(x for x,y in group)
    top = min(y for x,y in group)
    bottom = max(y for x,y in group)
    if (right-left+1)*(bottom-top+1)==len(group):
        return left,top,right-left+1,bottom-top+1
    heights = [0]*(right-left+2)
    best_key = None
    for y in range(top,bottom+1):
        stack = []
        for i in range(len(heights)):
            heights[i] = heights[i]+1 if (left+i,y) in group else 0
            h = heights[i]
            start = i
            while stack and stack[-1][1]>h:
                start,old = stack.pop()
                w = i-start
                key = (w*old,-abs(w-old),-y,-start)
                if best_key is None or key>best_key:
                    best_key,best = key,(left+start,y-old+1,w,old)
            if h and (not stack or stack[-1][1]<h):
                stack.append((start,h))
    return best

def disjoint(pixels, width):
    by_color = defaultdict(list)
    for pos,color in enumerate(pixels):
        if color is not None:
            by_color[color].append((pos%width,pos//width))
    runs = []
    for color,points in by_color.items():
        pending = list(components(points))
        while pending:
            group = pending.pop()
            x,y,w,h = largest(group)
            runs.append([x,y,w,h,color])
            if len(group)>w*h:
                group.difference_update((xx,yy) for yy in range(y,y+h) for xx in range(x,x+w))
                pending.extend(components(group))
    return sorted(runs,key=lambda r:(r[1],r[0]))

def overpaint(pixels,width,height,seed,order):
    """Merge same-colour boxes across future opaque colours; holes always block."""
    by_color = defaultdict(list)
    for x,y,w,h,color in seed:
        by_color[color].append((x,y,x+w,y+h))
    remaining = set(order)
    runs = []
    for color in order:
        # An integral image makes each proposed union a constant-time legality check.
        stride = width+1
        blocked = [0]*((height+1)*stride)
        for y in range(height):
            count = 0
            for x in range(width):
                count += pixels[y*width+x] not in remaining
                blocked[(y+1)*stride+x+1] = count + blocked[y*stride+x+1]
        boxes = sorted(by_color[color],key=lambda b:(b[1],b[0]))
        while boxes:
            x,y,r,b = boxes.pop(0)
            i=0
            while i<len(boxes):
                ox,oy,orr,ob = boxes[i]
                a,c,d,e = min(x,ox),min(y,oy),max(r,orr),max(b,ob)
                if blocked[e*stride+d]-blocked[e*stride+a]-blocked[c*stride+d]+blocked[c*stride+a]==0:
                    x,y,r,b=a,c,d,e
                    boxes.pop(i)
                else:
                    i+=1
            runs.append([x,y,r-x,b-y,color])
        remaining.remove(color)
    return runs

def optimize(grid):
    width,height,original = grid['width'],grid['height'],grid['runs']
    pixels = rasterize(width,height,original)
    greedy = disjoint(pixels,width)
    frequency = Counter(c for c in pixels if c is not None)
    # An input already using overpaint may contain hidden runs. They cannot
    # seed an arbitrary new layer order; derive safe seeds from final pixels.
    disjoint_input = sum(r[2]*r[3] for r in original)==sum(frequency.values())
    seed = min((original,greedy),key=len) if disjoint_input else greedy
    by_runs = Counter(r[4] for r in (original if disjoint_input else greedy))
    candidates = {'existing':original,'largest2d':greedy}
    for label,counts in [('area',frequency),('runs',by_runs)]:
        order = sorted(counts,key=lambda c:(-counts[c],c))
        candidates['overpaint-'+label] = overpaint(pixels,width,height,seed,order)
    for label,runs in candidates.items():
        if rasterize(width,height,runs)!=pixels:
            raise AssertionError(f'{label} differs from source raster')
    method = min(candidates,key=lambda k:len(candidates[k]))
    return dict(grid,runs=candidates[method]),method,{k:len(v) for k,v in candidates.items()}
