"""Camera calibration for Spoolwatch. Run once, on any machine with a screen.

  1) snap   : save frames from the printer camera
       python calibrate.py snap --ip IP --code CODE --out shots --n 1
  2) lens   : (recommended, 110 deg lens) hold a printed chessboard inside the chamber in ~15 poses,
              snap them, then:
       python calibrate.py lens shots/chess_*.jpg --cols 9 --rows 6 --out calib.json
  3) bed    : snap the empty plate with the bed at Z=0 (after homing) and again lowered, e.g. Z=150
              (move it in Bambu Studio > Device > Z jog). Click the 4 plate corners in each image in order:
              front-left, front-right, back-right, back-left.
       python calibrate.py bed shots/z0.jpg:0 shots/z150.jpg:150 --out calib.json
     Points other than plate corners: --xy "x,y;x,y;..." (bed mm, same order you click).
  4) check  : overlay the projected bed + grid on a frame to eyeball the fit
       python calibrate.py check shots/z0.jpg:0 --calib calib.json
"""
import argparse, glob, os, sys
import cv2
import numpy as np
from vision import Calib, fit_projection, bed_homography

BEDS = {"256": (0, 0, 256, 256), "a1mini": (0, 0, 180, 180), "h2d": (0, 0, 350, 320)}  # X1/P1/P2S/A1 = 256


def cmd_snap(a):
    from bambu import Camera
    os.makedirs(a.out, exist_ok=True)
    for i, jpg in enumerate(Camera(a.ip, a.code).frames()):
        p = os.path.join(a.out, f"{a.prefix}{i:02d}.jpg")
        open(p, "wb").write(jpg); print("saved", p)
        if i + 1 >= a.n:
            break


def cmd_lens(a):
    files = sorted(sum((glob.glob(f) for f in a.images), []))
    objp = np.zeros((a.rows * a.cols, 3), np.float32)
    objp[:, :2] = np.mgrid[0:a.cols, 0:a.rows].T.reshape(-1, 2) * a.square
    obj, img, size = [], [], None
    for f in files:
        g = cv2.imread(f, cv2.IMREAD_GRAYSCALE); size = g.shape[::-1]
        ok, corners = cv2.findChessboardCorners(g, (a.cols, a.rows))
        print(f, "ok" if ok else "no board")
        if ok:
            obj.append(objp)
            img.append(cv2.cornerSubPix(g, corners, (11, 11), (-1, -1), (3, 30, 1e-3)))
    if len(obj) < 8:
        sys.exit(f"only {len(obj)} usable views; need >= 8")
    rms, K, dist, *_ = cv2.calibrateCamera(obj, img, size, None, None)
    print(f"lens RMS reprojection error: {rms:.3f} px (good < 1.0)")
    old = Calib.load(a.out) if os.path.exists(a.out) else None
    Calib(old.P if old else np.zeros((3, 4)), size, K, dist, BEDS[a.bed]).save(a.out)
    print("saved lens model to", a.out, "- now run `bed` (it must be redone after lens)")


def _click(path, n, calib):
    img = cv2.imread(path)
    if calib:
        img = calib.undistort(img)
    pts, names = [], ["front-left", "front-right", "back-right", "back-left"]
    win = "click points (Backspace undo, Enter done)"

    def on(ev, x, y, *_):
        if ev == cv2.EVENT_LBUTTONDOWN and len(pts) < n:
            pts.append((x, y))
    cv2.namedWindow(win, cv2.WINDOW_NORMAL); cv2.setMouseCallback(win, on)
    while True:
        show = img.copy()
        for i, p in enumerate(pts):
            cv2.drawMarker(show, p, (0, 0, 255), cv2.MARKER_CROSS, 20, 2)
            cv2.putText(show, str(i + 1), (p[0] + 6, p[1] - 6), 0, 0.7, (0, 0, 255), 2)
        nxt = names[len(pts)] if n == 4 and len(pts) < 4 else f"point {len(pts) + 1}/{n}"
        cv2.putText(show, f"click: {nxt}" if len(pts) < n else "Enter to accept", (20, 40), 0, 1, (0, 255, 255), 2)
        cv2.imshow(win, show)
        k = cv2.waitKey(30)
        if k in (13, 10) and len(pts) == n: break
        if k == 8 and pts: pts.pop()
        if k == 27: sys.exit("aborted")
    cv2.destroyWindow(win)
    return pts


def cmd_bed(a):
    calib = Calib.load(a.out) if os.path.exists(a.out) else None
    if calib is not None and calib.K is None:
        calib = None
    x0, y0, x1, y1 = BEDS[a.bed]
    xy = [tuple(map(float, p.split(","))) for p in a.xy.split(";")] if a.xy else [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    world, image, size = [], [], None
    for spec in a.shots:
        path, z = spec.rsplit(":", 1)
        size = cv2.imread(path).shape[1::-1]
        for (bx, by), uv in zip(xy, _click(path, len(xy), calib)):
            world.append((bx, by, -float(z))); image.append(uv)  # bed lowered by z -> world z = -z
    if len({w[2] for w in world}) < 2:
        sys.exit("need shots at >= 2 different bed heights")
    P, err = fit_projection(world, image)
    print(f"bed fit RMS error: {err:.2f} px (good < 3)")
    Calib(P, size, calib.K if calib else None, calib.dist if calib else None, BEDS[a.bed]).save(a.out)
    print("saved", a.out)


def cmd_check(a):
    c = Calib.load(a.calib)
    path, z = a.shot.rsplit(":", 1)
    img = c.undistort(cv2.imread(path))
    H = bed_homography(c.P, float(z))
    x0, y0, x1, y1 = c.bed
    for g in range(0, 401, 32):
        for line in ([(min(g, x1), y0), (min(g, x1), y1)], [(x0, min(g, y1)), (x1, min(g, y1))]):
            uv = cv2.perspectiveTransform(np.float32([line]), H)[0]
            cv2.line(img, tuple(map(int, uv[0])), tuple(map(int, uv[1])), (0, 255, 0), 1)
    out = os.path.splitext(path)[0] + "_check.jpg"
    cv2.imwrite(out, img); print("wrote", out, "- green grid must sit on the plate")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("snap"); s.add_argument("--ip", required=True); s.add_argument("--code", required=True)
    s.add_argument("--out", default="shots"); s.add_argument("--n", type=int, default=1); s.add_argument("--prefix", default="shot_")
    s = sp.add_parser("lens"); s.add_argument("images", nargs="+"); s.add_argument("--cols", type=int, default=9)
    s.add_argument("--rows", type=int, default=6); s.add_argument("--square", type=float, default=1.0); s.add_argument("--out", default="calib.json")
    s = sp.add_parser("bed"); s.add_argument("shots", nargs="+", help="image:bedZ"); s.add_argument("--xy"); s.add_argument("--out", default="calib.json")
    s = sp.add_parser("check"); s.add_argument("shot", help="image:bedZ"); s.add_argument("--calib", default="calib.json")
    for p in sp.choices.values():
        p.add_argument("--bed", choices=BEDS, default="256", help="plate size: 256 (X1/P1/P2S), a1mini, h2d")
    a = ap.parse_args()
    {"snap": cmd_snap, "lens": cmd_lens, "bed": cmd_bed, "check": cmd_check}[a.cmd](a)
