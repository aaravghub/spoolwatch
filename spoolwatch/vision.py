"""Geometry, G-code model and the G-code-aware failure detector.

World frame = printer frame fixed to the camera: X/Y = bed coords (mm), Z = 0 at the nozzle plane.
The P1S bed drops as the print grows, so a part point at height h is at world z = h - Zcur
(and the bed surface itself is at z = -Zcur)."""
import io, json, re, zipfile
from collections import deque
import cv2
import numpy as np

# ---------------- camera model ----------------

def fit_projection(world_pts, image_pts):
    """DLT: 3x4 P from >= 6 non-coplanar 3D<->2D points (no intrinsics needed). Returns P, RMS px error."""
    X, x = np.asarray(world_pts, float), np.asarray(image_pts, float)
    if len(X) < 6:
        raise ValueError("need >= 6 points, on at least two bed heights")
    # normalise for numerical stability (Hartley)
    def norm(p):
        c = p.mean(0); s = np.sqrt(p.shape[1]) / np.mean(np.linalg.norm(p - c, axis=1))
        T = np.eye(p.shape[1] + 1); T[:-1, :-1] *= s; T[:-1, -1] = -s * c
        return T, (np.c_[p, np.ones(len(p))] @ T.T)
    T3, Xn = norm(X); T2, xn = norm(x)
    A = []
    for (Xw, Yw, Zw, W), (u, v, _) in zip(Xn, xn):
        A.append([Xw, Yw, Zw, W, 0, 0, 0, 0, -u * Xw, -u * Yw, -u * Zw, -u * W])
        A.append([0, 0, 0, 0, Xw, Yw, Zw, W, -v * Xw, -v * Yw, -v * Zw, -v * W])
    P = np.linalg.inv(T2) @ np.linalg.svd(np.array(A))[2][-1].reshape(3, 4) @ T3
    err = np.sqrt(np.mean(np.sum((project(P, X) - x) ** 2, axis=1)))
    return P / np.linalg.norm(P), err


def project(P, pts):
    h = np.c_[np.asarray(pts, float), np.ones(len(pts))] @ P.T
    return h[:, :2] / h[:, 2:3]


def bed_homography(P, zcur):
    """Maps bed (x, y) to image pixels when the bed has dropped by zcur."""
    return np.column_stack([P[:, 0], P[:, 1], P[:, 3] - zcur * P[:, 2]])


class Calib:
    """Saved by calibrate.py. K/dist optional (lens step); P works on undistorted frames."""

    def __init__(self, P, size, K=None, dist=None, bed=(0, 0, 256, 256)):
        self.P, self.size, self.bed = np.asarray(P, float), tuple(size), bed
        self.K = None if K is None else np.asarray(K, float)
        self.dist = None if dist is None else np.asarray(dist, float)
        self._maps = None

    def undistort(self, img):
        if self.K is None:
            return img
        if self._maps is None:
            self._maps = cv2.initUndistortRectifyMap(self.K, self.dist, None, self.K, self.size, cv2.CV_16SC2)
        return cv2.remap(img, *self._maps, cv2.INTER_LINEAR)

    def save(self, path):
        with open(path, "w") as f:
            json.dump({"P": self.P.tolist(), "size": self.size, "bed": self.bed,
                       "K": None if self.K is None else self.K.tolist(),
                       "dist": None if self.dist is None else self.dist.tolist()}, f, indent=1)

    @classmethod
    def load(cls, path):
        with open(path) as f: d = json.load(f)
        return cls(d["P"], d["size"], d.get("K"), d.get("dist"), tuple(d.get("bed", (0, 0, 256, 256))))

# ---------------- G-code ----------------

_NUM = re.compile(r"([XYZEF])(-?\d*\.?\d+)")


class GcodeModel:
    """Extrusion segments grouped by layer. layers[i] = (z_mm, Nx4 array of x0,y0,x1,y1)."""

    def __init__(self, text):
        x = y = z = last_e = 0.0
        rel_e, by_z = True, {}
        for line in text.splitlines():
            line = line.split(";", 1)[0].strip()
            if not line:
                continue
            cmd = line.split(None, 1)[0]
            if cmd == "M82": rel_e = False
            elif cmd == "M83": rel_e = True
            elif cmd in ("G0", "G1", "G2", "G3"):
                p = dict((k, float(v)) for k, v in _NUM.findall(line))
                nx, ny, nz = p.get("X", x), p.get("Y", y), p.get("Z", z)
                if "E" in p:
                    de = p["E"] if rel_e else p["E"] - last_e
                    last_e = last_e if rel_e else p["E"]
                    # shortcut: arcs (G2/G3) drawn as chords, fine at camera resolution
                    if de > 0 and (nx, ny) != (x, y):
                        by_z.setdefault(round(nz, 3), []).append((x, y, nx, ny))
                x, y, z = nx, ny, nz
            elif cmd == "G92" and "E" in line:
                last_e = float(dict(_NUM.findall(line)).get("E", 0))
        self.layers = [(zz, np.array(s, float)) for zz, s in sorted(by_z.items()) if len(s) >= 3]

    @classmethod
    def load(cls, path, plate=1):
        if path.lower().endswith(".3mf"):
            with zipfile.ZipFile(path) as zf:
                names = [n for n in zf.namelist() if n.endswith(".gcode")]
                pick = f"Metadata/plate_{plate}.gcode"
                return cls(zf.read(pick if pick in names else names[0]).decode("utf-8", "ignore"))
        return cls(open(path, encoding="utf-8", errors="ignore").read())

    def z_for_layer(self, layer_num):
        """Bambu layer_num is 1-based. Clamp so a bad report never indexes out of range."""
        return self.layers[max(0, min(layer_num, len(self.layers)) - 1)][0]

# ---------------- detector ----------------

class Detector:
    """Compares each frame with (a) the empty-bed reference warped to the current bed height and
    (b) the footprint the G-code says should exist. Flags:
      spaghetti/blob : a persistent changed blob outside the expected footprint
      detached/air   : expected footprint shows no change from the empty bed
    A pixel-wise MIN of the last `window` diffs removes the moving toolhead; the gantry's swept volume
    (from the G-code's Y range) is ignored for the spaghetti check. Blind spot: material hidden behind it."""

    def __init__(self, calib, model, scale=0.5, diff_thresh=30, line_px=4, margin_px=14,
                 max_blob_px=400, min_coverage=0.25, min_layer=3, window=4, strikes=3):
        self.c, self.m, self.s = calib, model, scale
        self.diff_thresh, self.line_px, self.margin_px = diff_thresh, line_px, margin_px
        self.max_blob_px, self.min_coverage, self.min_layer = max_blob_px, min_coverage, min_layer
        self.diffs, self.strikes_needed, self.bad = deque(maxlen=window), strikes, 0
        self.recent, self.armed = deque(maxlen=window), False
        self.ref = self.ref_z = None
        S = np.diag([scale, scale, 1.0])
        self.P = S @ calib.P  # work at reduced resolution
        self.wh = (int(calib.size[0] * scale), int(calib.size[1] * scale))

    def _prep(self, img):
        g = cv2.cvtColor(self.c.undistort(img), cv2.COLOR_BGR2GRAY) if img.ndim == 3 else self.c.undistort(img)
        g = cv2.resize(g, self.wh, interpolation=cv2.INTER_AREA)
        return cv2.GaussianBlur(g, (5, 5), 0)

    def set_reference(self, img, layer_num=1):
        """Median of several frames. Best: layer_num=0, the prepare phase (empty plate, bed-leveling sweeps the
        toolhead everywhere, bed near Z=0). Fallback: layer 1 (toolhead lingers over the part)."""
        self.ref, self.ref_layer = self._prep(img), layer_num
        self.ref_z = 0.0 if layer_num < 1 else self.m.z_for_layer(layer_num)
        self.diffs.clear(); self.recent.clear(); self.armed = False

    def expected_mask(self, layer_num, first=0, last=None):
        """Footprint of layers[first:last] (default: everything up to layer_num) as seen at layer_num's bed height."""
        zcur = self.m.z_for_layer(layer_num)
        mask = np.zeros(self.wh[::-1], np.uint8)
        for h, seg in self.m.layers[first:layer_num if last is None else last]:
            n = len(seg)
            pts = np.r_[np.c_[seg[:, :2], np.full(n, h - zcur)], np.c_[seg[:, 2:], np.full(n, h - zcur)]]
            uv = np.round(project(self.P, pts)).astype(np.int32)
            lines = np.stack([uv[:n], uv[n:]], 1)
            cv2.polylines(mask, list(lines), False, 255, self.line_px)
        return mask, zcur

    def bed_mask(self, zcur):
        x0, y0, x1, y1 = self.c.bed
        H = bed_homography(self.P, zcur)
        corners = cv2.perspectiveTransform(np.float32([[[x0, y0]], [[x1, y0]], [[x1, y1]], [[x0, y1]]]), H)
        m = np.zeros(self.wh[::-1], np.uint8)
        cv2.fillPoly(m, [np.round(corners).astype(np.int32).reshape(-1, 2)], 255)
        return m

    def head_mask(self, layer_num, margin_y=40, height=70):
        """Image area the toolhead + X gantry can occupy: bed-wide box over the current layer's Y range,
        from the nozzle plane up `height` mm. On a P1S the gantry spans X and stays within the part's Y."""
        seg = self.m.layers[max(0, min(layer_num, len(self.m.layers)) - 1)][1]
        y0, y1 = seg[:, [1, 3]].min() - margin_y, seg[:, [1, 3]].max() + margin_y
        box = np.array([(x, y, z) for x in (-30, 290) for y in (y0, y1) for z in (0, height)], float)
        m = np.zeros(self.wh[::-1], np.uint8)
        cv2.fillConvexPoly(m, cv2.convexHull(np.round(project(self.P, box)).astype(np.int32)), 255)
        return m > 0

    def update(self, img, layer_num):
        """Returns (should_pause, info dict). Call once per camera frame."""
        if self.ref is None:
            raise RuntimeError("call set_reference() first")
        frame = self._prep(img)
        exp, zcur = self.expected_mask(layer_num)
        # warp empty-bed reference from its bed height to the current one
        Hc, Hr = bed_homography(self.P, zcur), bed_homography(self.P, self.ref_z)
        ref = cv2.warpPerspective(self.ref, Hc @ np.linalg.inv(Hr), self.wh, borderMode=cv2.BORDER_REPLICATE)
        self.recent.append(frame)
        self.diffs.append((cv2.absdiff(frame, ref) > self.diff_thresh).astype(np.uint8))
        changed = np.minimum.reduce(list(self.diffs))  # persists across frames = not the moving toolhead
        bed = self.bed_mask(zcur) > 0
        near = (cv2.dilate(exp, np.ones((self.margin_px * 2 + 1,) * 2, np.uint8)) > 0) | self.head_mask(layer_num)
        # largest connected changed blob outside the footprint, in working-scale px (one clump, not scattered noise)
        n, _, stats, _ = cv2.connectedComponentsWithStats((changed.astype(bool) & bed & ~near).astype(np.uint8))
        outside = int(stats[1:, cv2.CC_STAT_AREA].max()) if n > 1 else 0
        # coverage only where layers printed AFTER the reference sit (the reference already holds layer 1)
        old, _ = self.expected_mask(layer_num, 0, max(self.ref_layer, 0))
        new = (exp > 0) & (cv2.dilate(old, np.ones((9, 9), np.uint8)) == 0)
        coverage = cv2.dilate(changed, np.ones((5, 5), np.uint8))[new].mean() if new.sum() > 50 else 1.0
        reasons = []
        if not self.armed and len(self.diffs) == self.diffs.maxlen:
            # arming: change already persistent outside the footprint = toolhead burned into the reference
            # (it lingered during layer 1). Patch those pixels from the latest frames and restart the window.
            ghost = changed.astype(bool) & bed & ~near
            ref[ghost] = np.median(np.stack(self.recent), 0).astype(np.uint8)[ghost]
            self.ref, self.ref_z, self.armed = ref, zcur, True
            self.diffs.clear()
        if self.armed and len(self.diffs) == self.diffs.maxlen:
            if outside > self.max_blob_px: reasons.append(f"spaghetti/blob: {outside} px blob outside G-code footprint")
            if layer_num >= self.min_layer and coverage < self.min_coverage:
                reasons.append(f"detached/air-print: only {coverage:.0%} of expected part visible")
        self.bad = self.bad + 1 if reasons else 0
        info = {"layer": layer_num, "z": zcur, "outside": outside, "coverage": coverage, "reasons": reasons,
                "changed": changed, "expected": exp}
        return self.bad >= self.strikes_needed, info


class Classifier:
    """Optional learned check (model from train.py). ONNX via cv2.dnn: no torch needed at runtime."""

    def __init__(self, onnx_path, labels_path, threshold=0.8, size=224):
        self.net, self.size, self.th = cv2.dnn.readNetFromONNX(onnx_path), size, threshold
        self.labels = json.load(open(labels_path))

    def __call__(self, img):
        blob = cv2.dnn.blobFromImage(img, 1 / 255.0, (self.size, self.size), swapRB=True)
        blob = (blob - np.array([0.485, 0.456, 0.406]).reshape(1, 3, 1, 1)) / np.array([0.229, 0.224, 0.225]).reshape(1, 3, 1, 1)
        self.net.setInput(blob.astype(np.float32))
        z = self.net.forward()[0]
        p = np.exp(z - z.max()); p /= p.sum()
        i = int(p.argmax())
        return self.labels[i], float(p[i]), (self.labels[i] != "ok" and p[i] >= self.th)
