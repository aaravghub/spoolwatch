"""Offline self-check: synthetic camera + G-code cube. python selftest.py  -> 'ALL PASS'"""
import cv2
import numpy as np
from vision import Calib, Detector, GcodeModel, bed_homography, fit_projection, project

rng = np.random.default_rng(1)
W, H = 1280, 720


def look_at(eye, target, f=650):
    z = np.subtract(target, eye, dtype=float); z /= np.linalg.norm(z)
    x = np.cross(z, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.stack([x, y, z]); K = np.array([[f, 0, W / 2], [0, f, H / 2], [0, 0, 1]])
    return K @ np.c_[R, -R @ eye]


TRUE_P = look_at([-10, -40, 40], [128, 140, -90])  # front-left, above, looking down at the bed


def cube_gcode(size=30, x0=110, y0=110, layers=60, lh=0.2):
    g = ["M83", "G28"]
    for i in range(1, layers + 1):
        z = round(i * lh, 2); g.append(f"G1 Z{z + 0.4} F600"); g.append(f"G0 X{x0} Y{y0}"); g.append(f"G1 Z{z}")
        for x, y in [(x0 + size, y0), (x0 + size, y0 + size), (x0, y0 + size), (x0, y0)]:
            g.append(f"G1 X{x} Y{y} E1.2")
        for k in range(1, size, 2):  # infill
            g.append(f"G0 X{x0 + k} Y{y0}"); g.append(f"G1 X{x0 + k} Y{y0 + size} E1.0")
    return "\n".join(g)


PLATE = cv2.GaussianBlur((rng.random((256, 256)) * 40 + 50).astype(np.uint8), (3, 3), 0)


def render(model, layer, spaghetti=False, detached=False, head=True, leveling=False):
    zcur = model.z_for_layer(layer)
    img = np.full((H, W), 25, np.uint8)
    cv2.warpPerspective(PLATE, bed_homography(TRUE_P, zcur), (W, H), img, borderMode=cv2.BORDER_TRANSPARENT)
    if not detached and layer > 0:
        for h, seg in model.layers[:layer]:
            n = len(seg)
            uv = np.round(project(TRUE_P, np.r_[np.c_[seg[:, :2], np.full(n, h - zcur)], np.c_[seg[:, 2:], np.full(n, h - zcur)]])).astype(np.int32)
            cv2.polylines(img, list(np.stack([uv[:n], uv[n:]], 1)), False, 220, 3)
    if spaghetti:
        pts = project(TRUE_P, np.c_[np.linspace(30, 90, 40), 60 + 15 * np.sin(np.linspace(0, 12, 40)), np.full(40, -zcur)])
        cv2.polylines(img, [np.round(pts).astype(np.int32)], False, 230, 6)
        pts = project(TRUE_P, np.c_[np.linspace(170, 230, 40), 200 + 10 * np.cos(np.linspace(0, 9, 40)), np.full(40, -zcur)])
        cv2.polylines(img, [np.round(pts).astype(np.int32)], False, 230, 6)
    if head:  # toolhead box near the part + X gantry bar spanning the bed, both at the nozzle plane and above
        tx, ty = (rng.uniform(0, 256), rng.uniform(0, 256)) if leveling else (rng.uniform(100, 150), rng.uniform(100, 150))
        for box, shade in (([tx - 20, tx + 20], 180), ([-20, 280], 120)):
            yy = [ty - 20, ty + 20] if shade == 180 else [ty + 10, ty + 30]
            zz = [0, 45] if shade == 180 else [30, 55]
            c = np.array([(x, y, z) for x in box for y in yy for z in zz], float)
            cv2.fillConvexPoly(img, cv2.convexHull(np.round(project(TRUE_P, c)).astype(np.int32)), shade)
    img = cv2.add(img, rng.integers(0, 6, img.shape, dtype=np.uint8))
    return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)


def fitted_calib():
    corners = [(0, 0), (256, 0), (256, 256), (0, 256)]
    world = [(x, y, -z) for z in (0, 150) for x, y in corners]
    uv = project(TRUE_P, world) + rng.normal(0, 1.0, (8, 2))  # 1 px click error
    P, err = fit_projection(world, uv)
    assert err < 3, err
    test = np.c_[rng.uniform(0, 256, (50, 2)), -rng.uniform(0, 150, 50)]
    e = np.linalg.norm(project(P, test) - project(TRUE_P, test), axis=1).max()
    assert e < 6, f"DLT max error {e:.1f}px"
    print(f"PASS calibration: click RMS {err:.2f}px, max reprojection error on 50 random points {e:.2f}px")
    return Calib(P, (W, H))


def run_case(calib, model, name, until, **kw):
    d = Detector(calib, model)
    d.set_reference(np.median(np.stack([render(model, 0, leveling=True) for _ in range(9)]), 0).astype(np.uint8), 0)  # prepare phase: bed leveling sweeps the head
    for layer in range(2, until + 1):
        bad_now = layer >= until - 8
        pause, info = d.update(render(model, layer, **{k: v and bad_now for k, v in kw.items()}), layer)
        if pause:
            assert bad_now or not kw, f"{name}: paused at layer {layer} before the failure started"
            return True, layer, info
    return False, until, info


def main():
    model = GcodeModel(cube_gcode())
    assert len(model.layers) == 60 and abs(model.z_for_layer(60) - 12.0) < 1e-6, (len(model.layers), model.layers[-1][0])
    assert model.z_for_layer(999) == 12.0 and model.z_for_layer(0) == 0.2  # clamped
    print("PASS gcode: 60 layers, z 0.2..12.0, z-hops ignored")
    calib = fitted_calib()
    paused, layer, info = run_case(calib, model, "good", 60)
    assert not paused, f"false alarm at layer {layer}: {info['reasons']}"
    print(f"PASS good print: no pause over 59 layers (largest outside blob={info['outside']}px, coverage={info['coverage']:.2f})")
    paused, layer, info = run_case(calib, model, "spaghetti", 40, spaghetti=True)
    assert paused and any("spaghetti" in r for r in info["reasons"]), info["reasons"]
    print(f"PASS spaghetti: paused at layer {layer}: {info['reasons']}")
    paused, layer, info = run_case(calib, model, "detached", 40, detached=True)
    assert paused and any("detached" in r for r in info["reasons"]), info["reasons"]
    print(f"PASS detached: paused at layer {layer}: {info['reasons']}")
    loop_test(model, calib)
    print("ALL PASS")


def loop_test(model, calib):
    """Drives monitor.run with a fake printer: prepare phase -> layers -> spaghetti from layer 25."""
    import os, tempfile, monitor
    tmp = tempfile.mkdtemp()
    calib.save(os.path.join(tmp, "calib.json"))
    open(os.path.join(tmp, "job.gcode"), "w").write(cube_gcode())

    class Done(BaseException): pass  # monitor.run swallows Exception by design

    class Fake:
        def __init__(self): self.t = 0; self.paused_at = None
        def _layer(self): return max(0, (self.t - 12) // 2)  # 12 prepare frames, then 2 frames per layer
        def printing(self): return True
        def paused(self): return False
        def task(self): return "cube"
        def layer(self): return self._layer()
        def frame(self):
            self.t += 1
            L = self._layer()
            if L > 50: raise Done()
            return render(model, L, spaghetti=L >= 25, leveling=L == 0)
        def pause(self): self.paused_at = self._layer(); raise Done()
        def notify(self, msg): pass

    src = Fake()
    a = monitor.parse(["--calib", os.path.join(tmp, "calib.json"), "--gcode", os.path.join(tmp, "job.gcode"),
                       "--evidence", os.path.join(tmp, "ev"), "--poll", "0", "--ref-frames", "9", "--no-model"])
    import builtins; _p = builtins.print; builtins.print = lambda *x, **k: None
    try:
        monitor.run(a, src)
    except Done:
        pass
    finally:
        builtins.print = _p
    assert src.paused_at is not None and src.paused_at >= 25, f"loop paused at {src.paused_at}"
    assert any(f.endswith(".jpg") for f in os.listdir(os.path.join(tmp, "ev"))), "no evidence saved"
    print(f"PASS monitor loop: reference from prepare phase, paused at layer {src.paused_at}, evidence saved")


if __name__ == "__main__":
    main()
