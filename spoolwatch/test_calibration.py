"""The folded-paper calibration against a made-up wide-angle camera.   python test_calibration.py"""
import cv2
import numpy as np
from calibrate import PAPER, fit_paper
from vision import project

SIZE = (1280, 720)
K, D = np.array([[620, 0, 650], [0, 620, 352], [0, 0, 1.0]]), np.array([-.12, .01, 0, 0, 0.0])
_at = np.array([20.0, -60, 60]); _f = np.array([140.0, 150, -60]) - _at; _f /= np.linalg.norm(_f)
_r = np.cross(_f, [0, 0, 1]); _r /= np.linalg.norm(_r); R = np.array([_r, np.cross(_f, _r), _f]); T = -R @ _at


def see(points): return cv2.projectPoints(np.float64(points), cv2.Rodrigues(R)[0], T, K, D)[0][:, 0]


def corners(paper="letter", heights=(10, 60, 110), noise=0):
    """What a person would tap, as fractions of the picture."""
    w, d = PAPER[paper]; rng = np.random.default_rng(1)
    return [((see([(x, y, -z) for x, y in ((256 - w, 256), (256, 256), (256, 256 - d), (256 - w, 256 - d))]) + rng.normal(0, noise, (4, 2))) / SIZE).tolist() for z in heights]


if __name__ == "__main__":
    for paper in PAPER:
        taps = corners(paper, noise=1.5); taps[0][3] = None  # one corner hidden
        c, err = fit_paper([(z, [p and (p[0] * SIZE[0], p[1] * SIZE[1]) for p in row]) for z, row in zip((10, 60, 110), taps)], SIZE, paper)
        spots = [(x, y, -z) for x in (60, 128, 200) for y in (128, 200, 250) for z in (30, 90, 150)]
        off = np.linalg.norm(project(c.P, spots) - cv2.undistortPoints(see(spots).reshape(-1, 1, 2), c.K, c.dist, P=c.K)[:, 0], axis=1)
        print(f"{paper}: fit {err:.1f} px, elsewhere on the plate median {np.median(off):.1f} px"); assert err < 4 and np.median(off) < 6
    print("ALL PASS")
