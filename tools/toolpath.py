# One layer of a 24-tooth gear as a slicer would lay it: outer wall, inner wall, 45-degree infill.
# Writes SVG path data (viewBox 0 0 400 400) to site/src-data/toolpath.json.
import json, math, sys
import numpy as np

def gear(r_root, r_tip, teeth, k=8):
    pts = []
    for t in range(teeth):
        a0 = 2 * math.pi * t / teeth; w = 2 * math.pi / teeth
        prof = [(0, r_root), (.18, r_root), (.3, r_tip), (.62, r_tip), (.74, r_root), (1, r_root)]
        for f, r in prof: pts.append((200 + r * math.cos(a0 + f * w), 200 + r * math.sin(a0 + f * w)))
    return pts

def d(pts, close=True):
    s = 'M' + ' L'.join(f'{x:.1f} {y:.1f}' for x, y in pts)
    return s + (' Z' if close else '')

walls = [gear(150, 176, 24), gear(143, 169, 24)]
hole = [(200 + 38 * math.cos(a), 200 + 38 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 49)]
# infill: 45-degree lines clipped to the annulus 45..138
lines, flip = [], False
for c in np.arange(-300, 300, 11):
    seg, inside = [], []
    for s in np.linspace(-320, 320, 900):
        x, y = 200 + (s + c) / math.sqrt(2), 200 + (s - c) / math.sqrt(2)
        r = math.hypot(x - 200, y - 200)
        if 45 < r < 138: seg.append((x, y))
        elif seg: inside.append(seg); seg = []
    if seg: inside.append(seg)
    for sg in inside:
        if len(sg) > 2: lines.append(sg[::-1] if flip else sg); flip = not flip
infill = ' '.join(d([l[0], l[-1]], False) for l in lines)
out = {'viewBox': '0 0 400 400', 'walls': [d(w) for w in walls], 'hole': d(hole), 'infill': infill,
       'travel': d([p for w in walls for p in w] + [p for l in lines for p in (l[0], l[-1])], False)}
json.dump(out, open(sys.argv[1], 'w'))
print(len(lines), 'infill lines')
