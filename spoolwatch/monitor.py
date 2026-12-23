"""Spoolwatch runtime loop. Two sources:
  ha     : Home Assistant + ha-bambulab entities (camera, current layer, task name, pause button). Default.
  direct : straight to the printer (camera :6000, MQTT :8883). Needs LAN Only + Developer Mode.
G-code comes from --gcode (local file) or is fetched over FTPS by task name (needs the access code).
"""
import argparse, json, os, time, urllib.request
import cv2
import numpy as np
from vision import Calib, Classifier, Detector, GcodeModel


class HASource:
    def __init__(self, url, token, camera, layer, task, status, pause_button):
        self.url, self.h = url.rstrip("/"), {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        self.camera, self.layer_e, self.task_e, self.status_e, self.pause_e = camera, layer, task, status, pause_button

    def _req(self, path, body=None):
        r = urllib.request.Request(self.url + path, headers=self.h, data=None if body is None else json.dumps(body).encode())
        with urllib.request.urlopen(r, timeout=20) as resp:
            return resp.read()

    def _state(self, ent):
        return json.loads(self._req(f"/api/states/{ent}"))["state"]

    def frame(self):
        return cv2.imdecode(np.frombuffer(self._req(f"/api/camera_proxy/{self.camera}"), np.uint8), cv2.IMREAD_COLOR)

    def layer(self):
        try: return int(float(self._state(self.layer_e)))
        except (ValueError, KeyError): return 0

    def task(self): return self._state(self.task_e)
    def printing(self): return self._state(self.status_e).lower() in ("running", "printing", "prepare")
    def paused(self): return self._state(self.status_e).lower() in ("pause", "paused")
    def pause(self): self._req("/api/services/button/press", {"entity_id": self.pause_e})

    def notify(self, msg, title="Spoolwatch paused the print"):
        self._req("/api/services/persistent_notification/create", {"title": title, "message": msg})


class DirectSource:
    def __init__(self, ip, code, serial, rtsp=False):
        from bambu import Camera, Printer, RtspCamera
        self.p, self.frames = Printer(ip, code, serial), (RtspCamera if rtsp else Camera)(ip, code).frames()
        self.p.light(True)

    def frame(self): return cv2.imdecode(np.frombuffer(next(self.frames), np.uint8), cv2.IMREAD_COLOR)
    def layer(self): return int(self.p.get("layer_num", 0) or 0)
    def task(self): return self.p.get("subtask_name", "")
    def printing(self): return self.p.get("gcode_state", "") in ("RUNNING", "PREPARE")
    def paused(self): return self.p.get("gcode_state", "") == "PAUSE"
    def pause(self): self.p.pause()
    def notify(self, msg, title="Spoolwatch paused the print"): print(f"[notify] {title}: {msg}")


def load_gcode(a, task, cache):
    if a.gcode:
        return GcodeModel.load(a.gcode)
    from bambu import fetch_job_file
    dest = os.path.join(cache, "job.3mf")
    if not (a.ip and a.code and fetch_job_file(a.ip, a.code, task, dest)):
        raise RuntimeError(f"could not get G-code for task '{task}' (give --gcode, or --ip/--code with FTP enabled)")
    return GcodeModel.load(dest)


def save_evidence(a, src, img, layer, reasons, info, paused):
    stamp = time.strftime("%Y%m%d-%H%M%S")
    cv2.imwrite(os.path.join(a.evidence, f"{stamp}.jpg"), img)
    if info is not None:
        cv2.imwrite(os.path.join(a.evidence, f"{stamp}_changed.png"), info["changed"] * 255)
        cv2.imwrite(os.path.join(a.evidence, f"{stamp}_expected.png"), info["expected"])
    with open(os.path.join(a.evidence, f"{stamp}.json"), "w") as f:  # the dashboard lists these
        json.dump({"at": time.time(), "layer": layer, "task": src.task(), "reasons": reasons, "paused": paused}, f)
    return stamp


def trip(a, src, img, layer, reasons, info):
    """Save evidence, pause (unless dry run), notify, then wait out the pause."""
    if a.dry_run:  # nothing stops the print, so the same failure trips again every few frames: one record per 10 min
        if time.time() < getattr(a, "quiet_until", 0): return
        a.quiet_until = time.time() + 600
    stamp = save_evidence(a, src, img, layer, reasons, info, not a.dry_run)
    if a.dry_run:
        print("[spoolwatch] DRY RUN, would pause:", reasons); return
    src.pause(); src.notify(f"Layer {layer}: " + "; ".join(reasons) + f". Evidence: {stamp}.jpg")
    print("[spoolwatch] PAUSED:", reasons)
    t0 = time.time()
    while not src.paused() and time.time() - t0 < 60:  # printer takes a few s to report pause
        time.sleep(2)
    while src.paused():  # resume -> keep watching; cancel -> outer loop resets
        time.sleep(a.idle_poll)


def run(a, src, on=lambda **k: None):
    """on(layer=, score=) after each check, on(error=) when one fails (used by the dashboard)."""
    calib = None if a.classifier_only else Calib.load(a.calib)  # bed-slingers skip the geometry check, so no calibration
    clf = Classifier(a.model, a.labels, a.model_threshold) if a.model and os.path.exists(a.model) else None
    if a.classifier_only and not clf:
        raise SystemExit("--classifier-only needs a model (--model/--labels)")
    os.makedirs(a.evidence, exist_ok=True)
    det = task = None
    ref_frames, ref_layer, clf_bad, clf_warned = [], 0, 0, False
    print("[spoolwatch] waiting for a print")
    while True:
        try:
            if not src.printing():
                det, task, ref_frames, clf_warned = None, None, [], False
                clf_bad = a.quiet_until = 0
                time.sleep(a.idle_poll); continue
            if clf: clf.th = a.model_threshold  # the dashboard changes these while a print runs
            if a.classifier_only:  # bed-slingers (A1, A1 mini): the bed moves in Y, the G-code geometry check cannot apply
                img = src.frame()
                if img is not None and src.layer() >= a.min_layer:
                    label, p, bad = clf(img)
                    clf_bad = clf_bad + 1 if bad else 0
                    print(f"layer {src.layer()} classifier {label} {p:.0%}")
                    on(layer=src.layer(), score=1 - p if label == "ok" else p)
                    if clf_bad >= a.strikes:
                        trip(a, src, img, src.layer(), [f"classifier: {label} ({p:.0%})"], None)
                        clf_bad = 0
                time.sleep(a.poll); continue
            if det is None:
                task = src.task()
                model = load_gcode(a, task, a.evidence)
                det = Detector(calib, model, diff_thresh=a.diff_thresh, max_blob_px=a.max_blob_px,
                               min_coverage=a.min_coverage, min_layer=a.min_layer, strikes=a.strikes)
                print(f"[spoolwatch] watching '{task}', {len(model.layers)} layers")
            img, layer = src.frame(), src.layer()
            if img is None:
                time.sleep(a.poll); continue
            if det.ref is None:
                # median of frames = bed without the moving toolhead. Prepare phase (layer 0, bed leveling) is
                # clean; if it was too short, keep collecting on layer 1 and use that instead.
                if layer >= 1 and ref_frames and ref_layer == 0 and len(ref_frames) < a.ref_frames:
                    ref_frames = []
                ref_layer = min(layer, 1)
                ref_frames.append(img)
                if len(ref_frames) >= a.ref_frames and layer >= 1:
                    det.set_reference(np.median(np.stack(ref_frames), 0).astype(np.uint8), ref_layer)
                    print(f"[spoolwatch] reference captured from {'prepare phase' if ref_layer == 0 else 'layer 1'}")
                time.sleep(a.poll); continue
            if layer < 1:
                time.sleep(a.poll); continue
            for k in ("max_blob_px", "min_coverage", "min_layer"): setattr(det, k, getattr(a, k))
            det.strikes_needed = a.strikes
            pause, info = det.update(img, layer)
            score = None
            if clf:
                label, p, bad = clf(img)
                score = 1 - p if label == "ok" else p
                clf_bad = clf_bad + 1 if bad else 0
                if clf_bad >= a.strikes:
                    # The geometry check is primary here. On its own the classifier false-alarmed on a held-out dark,
                    # organic-shape print (5 frames in a row over threshold), so by default it only warns.
                    if a.classifier_pauses:
                        pause = True; info["reasons"].append(f"classifier: {label} ({p:.0%})")
                    elif not clf_warned:
                        save_evidence(a, src, img, layer, [f"classifier: {label} ({p:.0%})"], info, False)
                        src.notify(f"Layer {layer}: the classifier sees {label} ({p:.0%}). Not paused: the G-code check sees nothing wrong.",
                                   "Spoolwatch: check your print"); clf_warned = True
            print(f"layer {layer} z={info['z']:.2f} blob={info['outside']} coverage={info['coverage']:.2f} {info['reasons'] or ''}")
            on(layer=layer, score=score)
            if pause:
                trip(a, src, img, layer, info["reasons"], info)
                det.bad = clf_bad = 0
            time.sleep(a.poll)
        except Exception as e:  # network blips must not kill the watcher
            print("[spoolwatch] error:", repr(e)); on(error=str(e) or repr(e)); time.sleep(10)


def parse(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", choices=["ha", "direct"], default="ha")
    ap.add_argument("--ha-url", default="http://supervisor/core"); ap.add_argument("--ha-token", default=os.environ.get("SUPERVISOR_TOKEN", ""))
    ap.add_argument("--camera", default="camera.p1s_camera"); ap.add_argument("--layer-entity", default="sensor.p1s_current_layer")
    ap.add_argument("--task-entity", default="sensor.p1s_task_name"); ap.add_argument("--status-entity", default="sensor.p1s_print_status")
    ap.add_argument("--pause-entity", default="button.p1s_pause_printing")
    ap.add_argument("--ip"); ap.add_argument("--code"); ap.add_argument("--serial")
    ap.add_argument("--gcode"); ap.add_argument("--calib", default="calib.json")
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "model")
    ap.add_argument("--model", default=os.path.join(here, "model.onnx")); ap.add_argument("--labels", default=os.path.join(here, "labels.json"))
    ap.add_argument("--model-threshold", type=float, help="default: the threshold in metrics.json next to the model")
    ap.add_argument("--no-model", action="store_true", help="geometry check only")
    ap.add_argument("--classifier-pauses", action="store_true", help="with the G-code check, let the classifier pause too (default: it only warns)")
    ap.add_argument("--classifier-only", action="store_true", help="A1 / A1 mini (bed-slinger): skip the G-code check")
    ap.add_argument("--rtsp", action="store_true", help="direct source on X1 / H2 / P2S (RTSP camera)")
    ap.add_argument("--evidence", default="evidence")
    ap.add_argument("--diff-thresh", type=int, default=30); ap.add_argument("--max-blob-px", type=int, default=400)
    ap.add_argument("--min-coverage", type=float, default=0.25); ap.add_argument("--min-layer", type=int, default=3)
    ap.add_argument("--strikes", type=int, default=3); ap.add_argument("--ref-frames", type=int, default=9)
    ap.add_argument("--poll", type=float, default=2.0); ap.add_argument("--idle-poll", type=float, default=15.0)
    ap.add_argument("--dry-run", action="store_true", help="log + save evidence, never pause")
    a = ap.parse_args(argv)
    if a.no_model: a.model = None
    if a.model and a.model_threshold is None:
        m = os.path.join(os.path.dirname(a.model), "metrics.json")
        a.model_threshold = json.load(open(m))["threshold"] if os.path.exists(m) else 0.8
    return a


if __name__ == "__main__":
    a = parse()
    src = (HASource(a.ha_url, a.ha_token, a.camera, a.layer_entity, a.task_entity, a.status_entity, a.pause_entity)
           if a.source == "ha" else DirectSource(a.ip, a.code, a.serial, a.rtsp))
    run(a, src)
