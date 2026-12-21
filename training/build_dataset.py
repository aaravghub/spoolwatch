"""Turn the raw downloads into an image-folder dataset: ok / spaghetti.

  python build_dataset.py RAW_DIR OUT_DIR

Sources: SKZ plate cam (CC BY-SA 4.0), Bambu timelapses (CC BY 4.0), lekangji webcam photos (MIT).
ok        : SKZ frames with no defect box + Bambu timelapse frames from the first 70% of each clip
spaghetti : SKZ frames with a Spaghetti box + Bambu frames with real SKZ spaghetti crops pasted in
            (seamless clone). The paste keeps the model from learning "Bambu camera = ok".
Splits: SKZ keeps its own train/val/test; Bambu is split by clip (no frame leakage between splits).
"""
import argparse, glob, hashlib, os, random, shutil
import cv2
import numpy as np

SPAGHETTI, DEFECTS = 3, {3, 4, 5, 6, 7, 8}  # Spaghetti; any defect class (Stringing, Unterextrusion, ...)
rng = random.Random(0)


def boxes(txt):
    out = []
    for line in open(txt).read().split("\n"):
        p = line.split()
        if len(p) == 5:
            out.append((int(p[0]), *map(float, p[1:])))
    return out


def save(img, out, split, cls, name):
    d = os.path.join(out, split, cls); os.makedirs(d, exist_ok=True)
    cv2.imwrite(os.path.join(d, name + ".jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 90])


def paste(base, crops):
    img = base.copy(); h, w = img.shape[:2]
    for _ in range(rng.randint(1, 3)):
        c = rng.choice(crops)
        s = rng.uniform(0.15, 0.4) * w / max(c.shape[:2])
        c = cv2.resize(c, (max(8, int(c.shape[1] * s)), max(8, int(c.shape[0] * s))))
        if rng.random() < 0.5: c = c[:, ::-1].copy()
        hsv = cv2.cvtColor(c, cv2.COLOR_BGR2HSV)  # SKZ filament is mostly green: randomise colour
        hsv[..., 0] = (hsv[..., 0].astype(int) + rng.randint(0, 179)) % 180
        if rng.random() < 0.25: hsv[..., 1] = (hsv[..., 1] * 0.2).astype(np.uint8)  # white/grey filament
        if rng.random() < 0.25: hsv[..., 2] = (hsv[..., 2] * rng.uniform(0.2, 0.45)).astype(np.uint8)  # black filament
        c = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
        ch, cw = c.shape[:2]
        if ch >= h - 4 or cw >= w - 4: continue
        cx = rng.randint(cw // 2 + 2, w - cw // 2 - 3)
        cy = rng.randint(int(h * 0.45), h - ch // 2 - 3)  # lower half of the frame = plate area on Bambu cams
        mask = np.zeros(c.shape[:2], np.uint8); cv2.ellipse(mask, (cw // 2, ch // 2), (cw // 2 - 2, ch // 2 - 2), 0, 0, 360, 255, -1)
        try:
            img = cv2.seamlessClone(c, img, mask, (cx, cy), cv2.MIXED_CLONE)
        except cv2.error:
            pass
    return img


def lekangji(raw, out, counts):
    """github.com/lekangji/Print-Failure-Detection (MIT): webcam photos, ok/spaghetti + spaghetti boxes."""
    import zipfile
    z = os.path.join(raw, "zips", "lekangji.zip")
    if not os.path.exists(z):
        return
    zf = zipfile.ZipFile(z); names = set(zf.namelist())
    items = []
    for n in names:
        if not n.lower().endswith((".jpg", ".jpeg", ".png")): continue
        if "/dataset-classification/" in n:
            items.append((n, "ok" if "/ok/" in n else "spaghetti" if "/spaghetti/" in n else None))
        elif "/dataset-bounding/images/" in n:
            lab = n.replace("/images/", "/labels/").rsplit(".", 1)[0] + ".txt"
            if lab in names and zf.read(lab).strip():  # only frames with a spaghetti box
                items.append((n, "spaghetti"))
    for n, label in sorted(i for i in items if i[1]):
        img = cv2.imdecode(np.frombuffer(zf.read(n), np.uint8), cv2.IMREAD_COLOR)
        if img is None: continue
        if img.shape[1] > 640: img = cv2.resize(img, (640, int(img.shape[0] * 640 / img.shape[1])), interpolation=cv2.INTER_AREA)
        b = int(hashlib.md5(n.encode()).hexdigest(), 16) % 10
        split = "train" if b < 7 else "val" if b < 8 else "test_web"
        save(img, out, split, label, "lek_" + hashlib.md5(n.encode()).hexdigest()[:12])
        counts[(split, label)] = counts.get((split, label), 0) + 1


def heldout_clip(raw, out, counts):
    """A full-res Bambu timelapse never seen in training (ok frames) for the real-Bambu test."""
    p = os.path.join(raw, "heldout_ok.mp4")
    if not os.path.exists(p): return
    cap, frames = cv2.VideoCapture(p), []
    while True:
        ok, f = cap.read()
        if not ok: break
        frames.append(f)
    for k in np.linspace(len(frames) * 0.05, len(frames) * 0.7, 30).astype(int):
        f = frames[k]; f = cv2.resize(f, (640, int(f.shape[0] * 640 / f.shape[1])), interpolation=cv2.INTER_AREA)
        save(f, out, "test_bambu_real", "ok", f"heldout_{k:05d}")
        counts[("test_bambu_real", "ok")] = counts.get(("test_bambu_real", "ok"), 0) + 1


def main(raw, out):
    if os.path.exists(out): shutil.rmtree(out)
    crops, counts = [], {}
    for split in ("train", "val", "test"):
        dst = {"train": "train", "val": "val", "test": "test_skz"}[split]
        for jpg in glob.glob(os.path.join(raw, "skz", split, "*.jpg")):
            b = boxes(jpg[:-4] + ".txt"); cls = {x[0] for x in b}
            img = cv2.imread(jpg)
            if SPAGHETTI in cls:
                label = "spaghetti"
                if split == "train":  # crop library only from train frames
                    H, W = img.shape[:2]
                    for c, x, y, bw, bh in b:
                        if c == SPAGHETTI and bw * bh > 0.004:
                            x0, y0 = int((x - bw * 0.6) * W), int((y - bh * 0.6) * H)
                            x1, y1 = int((x + bw * 0.6) * W), int((y + bh * 0.6) * H)
                            crops.append(img[max(0, y0):y1, max(0, x0):x1].copy())
            elif not cls & DEFECTS:
                label = "ok"
            else:
                continue  # other defects: ambiguous for a 2-class model
            save(img, out, dst, label, "skz_" + os.path.basename(jpg)[:-4])
            counts[(dst, label)] = counts.get((dst, label), 0) + 1
    print(f"spaghetti crop library: {len(crops)}")
    lekangji(raw, out, counts)
    heldout_clip(raw, out, counts)
    import json
    review = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bambu_review.json")))
    for clip in sorted(glob.glob(os.path.join(raw, "bambu", "*"))):
        if os.path.basename(clip) in review["exclude"]:
            continue
        if os.path.basename(clip) in review["holdout_ok"]:  # hard negative: dark organic print, test only
            for f in sorted(glob.glob(os.path.join(clip, "f*.jpg"))):
                save(cv2.imread(f), out, "test_bambu_real", "ok", "hard_" + os.path.basename(f)[:-4])
                counts[("test_bambu_real", "ok")] = counts.get(("test_bambu_real", "ok"), 0) + 1
            continue
        bucket = int(hashlib.md5(os.path.basename(clip).encode()).hexdigest(), 16) % 10
        split = "train" if bucket < 7 else "val" if bucket < 8 else "test_bambu"
        for f in sorted(glob.glob(os.path.join(clip, "f*.jpg"))):
            if int(os.path.basename(f)[1:4]) > 70:
                continue  # late frames may show the failure that ended the clip
            img, name = cv2.imread(f), "bambu_" + os.path.basename(clip)[-40:] + "_" + os.path.basename(f)[:-4]
            save(img, out, split, "ok", name); counts[(split, "ok")] = counts.get((split, "ok"), 0) + 1
            if crops and rng.random() < 0.6:
                save(paste(img, crops), out, split, "spaghetti", name + "_paste")
                counts[(split, "spaghetti")] = counts.get((split, "spaghetti"), 0) + 1
    for k in sorted(counts): print(k, counts[k])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("raw"); ap.add_argument("out"); a = ap.parse_args()
    main(a.raw, a.out)
