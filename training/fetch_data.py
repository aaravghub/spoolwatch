"""Download the open datasets used to train the Spoolwatch classifier (no account needed).

  python fetch_data.py DATA_DIR [--timelapses 120]

Sources (attribution required, see ../MODEL_CARD.md):
  - DasKunststoffZentrumSKZ/Errors_Additive_Manufacturing_Plattform_Cam  (CC BY-SA 4.0) whole-plate camera,
    YOLO boxes incl. Spaghetti. Images are downscaled to 640 px JPEG on arrival.
  - v2thegreat/bambu-timelapse-dataset (CC BY 4.0) real Bambu P1/X1 chamber-camera timelapses, unlabeled.
"""
import argparse, csv, io, os, sys, tempfile, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np

SKZ = "DasKunststoffZentrumSKZ/Errors_Additive_Manufacturing_Plattform_Cam"
TL = "v2thegreat/bambu-timelapse-dataset"
URL = "https://huggingface.co/datasets/{}/resolve/main/{}"


def get(repo, path, tries=6):
    for i in range(tries):
        try:
            with urllib.request.urlopen(URL.format(repo, path), timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return b""  # e.g. a YOLO label file for an image with no boxes
            if i == tries - 1:
                print("FAILED", path, e, file=sys.stderr); return None
            time.sleep(10 * 2 ** i)
        except Exception as e:
            if i == tries - 1:
                print("FAILED", path, e, file=sys.stderr); return None
            time.sleep(10 * 2 ** i)  # HF rate-limits bursts (429)


def small(img, w=640):
    return cv2.resize(img, (w, int(img.shape[0] * w / img.shape[1])), interpolation=cv2.INTER_AREA)


def skz(out):
    from huggingface_hub import HfApi
    files = [f for f in HfApi().list_repo_files(SKZ, repo_type="dataset") if f.startswith("images/")]

    def one(f):
        split, name = f.split("/")[1], os.path.splitext(f.split("/")[-1])[0]
        dst = os.path.join(out, "skz", split, name + ".jpg")
        if os.path.exists(dst):
            return 1
        lab = get(SKZ, f"labels/{split}/{name}.txt")
        if lab is None:
            return 0  # never save an image whose labels failed: it would be mistaken for "ok"
        raw = get(SKZ, f)
        img = None if raw is None else cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return 0
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst[:-4] + ".txt", "wb").write(lab)
        cv2.imwrite(dst, small(img), [cv2.IMWRITE_JPEG_QUALITY, 90])
        return 1
    with ThreadPoolExecutor(6) as ex:
        n = 0
        for i, ok in enumerate(ex.map(one, files)):
            n += ok
            if i % 200 == 0: print(f"skz {i}/{len(files)}", flush=True)
    print(f"skz done: {n}/{len(files)}")


def timelapses(out, limit):
    rows = list(csv.DictReader(io.StringIO(get(TL, "train/timelapses/timelapses_metadata.csv").decode())))
    rows = [r for r in rows if r["extension"] == ".mp4" and int(r["num_frames"]) >= 60]
    rows = rows[::max(1, len(rows) // limit)][:limit]  # spread across users and dates

    def one(r):
        name = r["file_name"].replace("/", "_")[:-4]
        d = os.path.join(out, "bambu", name)
        if os.path.isdir(d):
            return 1
        raw = get(TL, r["file_name"])
        if raw is None:
            return 0
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as t:
            t.write(raw)
        cap, frames = cv2.VideoCapture(t.name), []
        while True:
            ok, f = cap.read()
            if not ok: break
            frames.append(f)
        cap.release(); os.unlink(t.name)
        if len(frames) < 20:
            return 0
        os.makedirs(d, exist_ok=True)
        # keep 12 frames spread over the clip; record position so training can drop late frames (failures end clips)
        for k in np.linspace(0, len(frames) - 1, 12).astype(int):
            cv2.imwrite(os.path.join(d, f"f{k * 100 // (len(frames) - 1):03d}.jpg"), small(frames[k]), [cv2.IMWRITE_JPEG_QUALITY, 90])
        return 1
    with ThreadPoolExecutor(4) as ex:
        print("timelapses done:", sum(ex.map(one, rows)), "/", len(rows))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--timelapses", type=int, default=120)
    ap.add_argument("--only", choices=["skz", "bambu"]); a = ap.parse_args()
    if a.only != "bambu": skz(a.out)
    if a.only != "skz": timelapses(a.out, a.timelapses)
