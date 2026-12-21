# Builds img/stages/{camera,gcode,change,verdict}.jpg from one real Bambu chamber frame.
import cv2, numpy as np, sys
src, out = sys.argv[1], sys.argv[2]
a = cv2.resize(cv2.imread(src), (1280, 800), interpolation=cv2.INTER_LANCZOS4)
k = 1280 / 960
blobs = [np.array(p, np.float32) * k for p in (
    [(200,330),(300,300),(400,310),(445,360),(420,420),(340,455),(260,485),(195,440)],
    [(700,300),(800,258),(885,280),(905,380),(885,472),(760,485),(698,420)])]
blobs = [b.astype(np.int32) for b in blobs]
hsv = cv2.cvtColor(a, cv2.COLOR_BGR2HSV)
blue = ((hsv[..., 0] > 100) & (hsv[..., 0] < 130) & (hsv[..., 1] > 110) & (hsv[..., 2] > 60)).astype(np.uint8) * 255
blue = cv2.morphologyEx(blue, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
n, lab, st, _ = cv2.connectedComponentsWithStats(blue)
blue = np.isin(lab, [i for i in range(1, n) if st[i, 4] > 400]).astype(np.uint8) * 255
fail = np.zeros(a.shape[:2], np.uint8)
for b in blobs: cv2.fillPoly(fail, [b], 255)
fail = cv2.GaussianBlur(fail, (0, 0), 6)

def dim(img, f): return (img * f).astype(np.uint8)
cv2.imwrite(out + '/camera.jpg', a, [cv2.IMWRITE_JPEG_QUALITY, 86])
# G-code footprint: the parts the file says exist, in blue, on a dimmed frame
g = dim(a, .45); m = blue > 0
g[m] = (0.35 * a[m] + 0.65 * np.array([255, 150, 40])).astype(np.uint8)
cs, _ = cv2.findContours(blue, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
cv2.drawContours(g, cs, -1, (255, 190, 90), 3, cv2.LINE_AA)
cv2.imwrite(out + '/gcode.jpg', g, [cv2.IMWRITE_JPEG_QUALITY, 86])
# What changed: everything dark except plastic the G-code does not explain
f = (fail / 255.0)[..., None]
c = (dim(a, .18) * (1 - f) + a * f).astype(np.uint8)
cv2.drawContours(c, cs, -1, (255, 190, 90), 2, cv2.LINE_AA)
cv2.imwrite(out + '/change.jpg', c, [cv2.IMWRITE_JPEG_QUALITY, 86])
# The strike: red outline around each unexplained blob
v = a.copy()
for b in blobs: cv2.polylines(v, [cv2.convexHull(b)], True, (40, 40, 235), 5, cv2.LINE_AA)
cv2.imwrite(out + '/verdict.jpg', v, [cv2.IMWRITE_JPEG_QUALITY, 86])
# What Spoolwatch sees (the spotlight layer): desaturated frame, footprint as a soft blue light,
# unexplained plastic as warm heat. No outlines.
grey = cv2.cvtColor(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
vis = (grey * .32 + np.array([40, 14, 4]) * 1.0).clip(0, 255)
bm = cv2.GaussianBlur(blue.astype(np.float32) / 255, (0, 0), 3)[..., None]
glow = cv2.GaussianBlur(blue.astype(np.float32) / 255, (0, 0), 18)[..., None]
vis = vis * (1 - bm * .85) + np.array([255, 160, 60]) * bm * .95 + np.array([255, 120, 30]) * glow * .55
g = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY).astype(np.float32)
tex = np.abs(g - cv2.GaussianBlur(g, (0, 0), 14))
tex = cv2.GaussianBlur(np.clip((tex - 6) / 18, 0, 1), (0, 0), 5)
heat = (fail / 255.0 * tex)[..., None]
vis = vis * (1 - heat * .8) + np.array([60, 170, 255]) * heat
cv2.imwrite(out + '/vision.jpg', vis.clip(0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 88])
