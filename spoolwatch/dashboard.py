"""Spoolwatch dashboard: one always-on process that watches every printer you add and serves a web page.
Finds Bambu printers on the network, so setup is typing each printer's access code into the page.
    python dashboard.py --data data --host 127.0.0.1 --port 8778
There is no login: bind it to a trusted address only (a Tailscale or home LAN address), never the internet.
"""
import argparse, glob, ipaddress, json, os, re, socket, ssl, threading, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cv2
import numpy as np
import bambu, calibrate, jobs, makerworld, monitor, slicer

UI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui")
MODELS = {"00M": "X1 Carbon", "00W": "X1", "03W": "X1E", "01S": "P1P", "01P": "P1S", "22E": "P2S",
          "030": "A1 mini", "039": "A1", "093": "H2S", "094": "H2D"}
BEDSLINGERS = ("030", "039")
PAPER_CAL = ("00M", "00W", "03W", "01S", "01P", "22E")  # CoreXY with a 256 mm plate: what the page can calibrate
HEIGHTS = (10, 60, 110)  # mm below the nozzle for the three calibration pictures
# what the page may change: name on monitor's options, lowest, highest
TUNE = {"model_threshold": (.5, .99), "strikes": (1, 10), "min_layer": (1, 100), "max_blob_px": (50, 5000), "min_coverage": (0, .9)}
ACTIVE = ("RUNNING", "PREPARE", "PAUSE")


class Stop(BaseException): """Ends a watcher. Not an Exception: monitor.run swallows those by design."""


def port_open(ip, port, timeout=1.0):
    try:
        socket.create_connection((ip, port), timeout=timeout).close(); return True
    except OSError:
        return False


def read_serial(ip):
    """A Bambu printer's TLS certificate names its serial number. Returns None for anything else."""
    try:
        with socket.create_connection((ip, 8883), timeout=1.5) as raw:
            raw.settimeout(5)
            with bambu._insecure_ctx().wrap_socket(raw, server_hostname=ip) as s:
                der = s.getpeercert(binary_form=True)
    except (OSError, ssl.SSLError):
        return None
    m = re.search(rb"\x55\x04\x03[\x0c\x13]\x0f([0-9A-Z]{15})", der)  # subject CN, 15 characters
    return m.group(1).decode() if m and b"BBL" in der else None


def scan():
    """{serial: ip} for the printers on this machine's /24."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("192.0.2.1", 9)); me = s.getsockname()[0]  # sends nothing: only asks which address is used
    ips = [str(h) for h in ipaddress.ip_network(me + "/24", strict=False).hosts()]
    with ThreadPoolExecutor(64) as ex:
        return {serial: ip for ip, serial in zip(ips, ex.map(read_serial, ips)) if serial}


class LiveSource(monitor.DirectSource):
    """DirectSource whose camera is shared between the detector and the page, and opened only when needed."""

    def __init__(self, ip, code, serial):
        self.code, self.stopped, self.viewed, self.was_printing = code, False, 0, False
        self.jpg, self.at, self.used, self.new = None, 0, 0, threading.Condition()
        self.p = bambu.Printer(ip, code, serial)
        self.cam = (bambu.Camera if port_open(ip, 6000, 3) else bambu.RtspCamera)(ip, code)
        threading.Thread(target=self._grab, daemon=True).start()

    def wanted(self):
        return not self.stopped and (self.p.get("gcode_state") in ACTIVE or time.time() - self.viewed < 30)

    def _grab(self):
        while not self.stopped:
            try:
                if not self.wanted():
                    time.sleep(0.5); continue
                frames = self.cam.frames()
                for jpg in frames:
                    with self.new:
                        self.jpg, self.at = jpg, time.time(); self.new.notify_all()
                    if not self.wanted(): break
                frames.close()
            except Exception as e:
                print("[camera]", repr(e)); time.sleep(5)

    def frame(self):
        with self.new:  # always a frame not judged before, or strikes would count one picture twice
            if not self.new.wait_for(lambda: self.at > self.used, 25):
                raise RuntimeError("no picture from the camera")
            self.used, jpg = self.at, self.jpg
        return cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)

    def printing(self):
        if self.stopped: raise Stop()
        now = super().printing()
        if now and not self.was_printing: self.p.light(True)  # steady light for the camera
        self.was_printing = now
        return now

    def paused(self):
        if self.stopped: raise Stop()
        return super().paused()

    def move(self, ip):
        self.p.c.connect_async(ip, 8883, 60); self.cam.__init__(ip, self.code)

    def close(self):
        self.stopped = True; self.p.c.disconnect(); self.p.c.loop_stop()


class Watch:
    """One printer: connects, waits for prints, checks them, for as long as the process lives."""

    def __init__(self, serial, ip, code, pausing, folder, tune=None):
        self.folder, self.model, self.busy, self.sending, self.trays = os.path.join(folder, serial), MODELS.get(serial[:3], "Bambu printer"), False, threading.Lock(), []
        self.shots, self.fit = {}, None
        self.serial, self.ip, self.code, self.src, self.stopped = serial, ip, code, None, False
        self.error, self.checked, self.scores, self.job, self.since = "", 0, {}, None, 0
        calib = os.path.join(folder, serial, "calib.json")
        self.geometry = serial[:3] not in BEDSLINGERS and os.path.exists(calib)
        self.a = monitor.parse(["--source", "direct", "--ip", ip, "--code", code, "--serial", serial, "--calib", calib,
                                "--evidence", os.path.join(folder, serial, "evidence"), "--idle-poll", "5"]
                               + ([] if self.geometry else ["--classifier-only"]))
        self.a.dry_run = not pausing
        self.normal = {**{k: getattr(self.a, k) for k in TUNE}, "classifier_pauses": False}
        for k, v in (tune or {}).items(): setattr(self.a, k, v)
        threading.Thread(target=self._run, daemon=True).start()
        threading.Thread(target=self._record, daemon=True).start()

    def get(self, k, d=None): return self.src.p.get(k, d) if self.src else d

    def tune(self): return {k: getattr(self.a, k) for k in self.normal}

    def spools(self):
        """Loaded filaments. slot: AMS number as the printer counts it (the one-spool AMS HT starts at 128), 254 for the spool holder."""
        ams = (self.get("ams") or {}).get("ams") or []
        now = [{"slot": int(a["id"]) if int(a["id"]) >= 128 else int(a["id"]) * 4 + int(t["id"]), "type": t["tray_type"], "idx": t.get("tray_info_idx", ""), "colour": "#" + (t.get("tray_color") or "808080")[:6]}
               for a in ams for t in a.get("tray") or [] if t.get("tray_type")]
        if now or not ams: self.trays = now  # some reports leave the trays out
        v = self.get("vt_tray") or {}
        return self.trays + ([{"slot": 254, "type": v["tray_type"], "idx": v.get("tray_info_idx", ""), "colour": "#" + (v.get("tray_color") or "808080")[:6]}] if v.get("tray_type") else [])

    def _record(self):
        """Keeps every print: when, how it ended, the score of each layer and the last picture."""
        now, saved, folder = None, 0, os.path.join(self.folder, "prints")
        def save():
            os.makedirs(folder, exist_ok=True); p = os.path.join(folder, now["id"])
            with open(p + ".tmp", "w") as f: json.dump(now, f)
            os.replace(p + ".tmp", p + ".json")
            if self.src and self.src.jpg and time.time() - self.src.at < 60:
                with open(p + ".jpg", "wb") as f: f.write(self.src.jpg)
        while not self.stopped:
            time.sleep(self.a.poll)
            try:
                st, task = self.get("gcode_state", ""), self.get("subtask_name", "")
                if not self.online() or not st: continue
                if now and (st not in ACTIVE or task != now["task"]):
                    now.update(end=time.time(), result={"FINISH": "Finished", "FAILED": "Stopped"}.get(st, "Ended")); save(); now = None
                if st not in ACTIVE: continue
                if not now:
                    last = next(iter(self.prints(1)), None)  # carry on with the same print after a restart
                    now = last if last and not last["end"] and last["task"] == task else {
                        "id": time.strftime("%Y%m%d-%H%M%S"), "task": task, "start": time.time(), "end": None, "result": "", "layers": 0, "scores": {}}
                    saved = 0
                now["layers"] = max(now["layers"], self.get("layer_num", 0) or 0); now["total"] = self.get("total_layer_num", 0) or 0
                if self.job == task: now["scores"].update({str(k): v for k, v in list(self.scores.items())})
                if time.time() - saved > 15: save(); saved = time.time()
            except Exception as e:
                print("[history]", repr(e))

    def prints(self, most=100):
        out = []
        for f in sorted(glob.glob(os.path.join(self.folder, "prints", "*.json")), reverse=True)[:most]:
            try:
                with open(f) as fh: out.append({**json.load(fh), "serial": self.serial, "picture": os.path.exists(f[:-4] + "jpg")})
            except (OSError, ValueError): continue
        return out

    def light(self):
        return next((x.get("mode") == "on" for x in self.get("lights_report") or [] if x.get("node") == "chamber_light"), None)

    def control(self, what):
        if not self.online(): raise ValueError("The printer is not reachable.")
        p, st = self.src.p, self.get("gcode_state")
        if what in ("light_on", "light_off"): return p.light(what == "light_on")
        if what == "pause" and st in ("RUNNING", "PREPARE"): return p.pause()
        if what == "resume" and st == "PAUSE": return p.resume()
        if what == "stop" and st in ACTIVE: return p.stop()
        raise ValueError("The printer is not in a state for that.")

    # ---- calibration from the page: three pictures of a folded sheet of paper ----

    def cal_move(self, step, clear):
        if self.serial[:3] not in PAPER_CAL: raise ValueError("This printer is calibrated from a computer. See the docs.")
        if clear is not True: raise ValueError("Take the finished print off the plate first.")
        with self.sending:
            if not self.online() or self.busy or self.get("gcode_state") in ACTIVE: raise ValueError("The printer is busy or not reachable.")
            if step == 0: self.shots, self.fit = {}, None
            self.src.p.light(True)
            # home, then lower the plate and hold the print head at the front right, out of the camera's way
            self.src.p.gcode(*(["G28"] if step == 0 else []), "G90", f"G1 Z{HEIGHTS[step]} F600", "G1 X250 Y5 F6000")

    def cal_shot(self, step):
        if not self.src or not self.src.jpg or time.time() - self.src.at > 10: raise ValueError("There is no fresh picture from the camera. Try again.")
        HEIGHTS[step]; self.shots[step] = self.src.jpg

    def cal_fit(self, points, paper):
        if paper not in calibrate.PAPER: raise ValueError("Unknown paper.")
        pics = {i: cv2.imdecode(np.frombuffer(j, np.uint8), cv2.IMREAD_COLOR) for i, j in self.shots.items()}
        if not pics: raise ValueError("Take the pictures first.")
        size = next(iter(pics.values())).shape[1::-1]
        rows = [(HEIGHTS[i], [(float(p[0]) * size[0], float(p[1]) * size[1]) if p else None for p in points[i]]) for i in pics]
        c, err = calibrate.fit_paper(rows, size, paper)
        self.fit = c, {i: cv2.imencode(".jpg", calibrate.draw_grid(c, img, HEIGHTS[i]))[1].tobytes() for i, img in pics.items()}
        return {"error": round(err, 1), "pictures": sorted(pics)}

    def cal_save(self):
        if not self.fit: raise ValueError("Mark the corners first.")
        os.makedirs(self.folder, exist_ok=True); self.fit[0].save(self.a.calib)

    def _run(self):
        while not self.stopped:
            try:
                self.src = LiveSource(self.ip, self.code, self.serial)
                if self.stopped: self.src.close(); return
                monitor.run(self.a, self.src, self._on)
            except Stop:
                return
            except Exception as e:  # printer switched off: keep trying
                print(f"[{self.serial}]", repr(e)); time.sleep(10)

    def _on(self, layer=None, score=None, error=""):
        self.error = error
        if error: return
        job = self.src.task()
        if job != self.job or (self.scores and layer < max(self.scores)):
            self.job, self.scores, self.since = job, {}, time.time()
        self.checked = time.time()
        if score is not None: self.scores[layer] = max(self.scores.get(layer, 0), round(float(score), 3))

    def online(self): return bool(self.src and self.src.p.c.is_connected())

    def move(self, ip):
        self.ip = self.a.ip = ip
        if self.src: self.src.move(ip)

    def stop(self):
        self.stopped = True
        if self.src: self.src.close()

    def events(self):
        out = []
        for f in sorted(glob.glob(os.path.join(self.a.evidence, "*.json")), reverse=True)[:60]:
            try:
                with open(f) as fh: e = json.load(fh)
            except (OSError, ValueError):  # being written right now
                continue
            out.append({**e, "serial": self.serial, "id": os.path.basename(f)[:-5]})
        return out

    def state(self, events):
        g = self.src.p.get if self.src else lambda k, d=None: d
        st = g("gcode_state", "")
        live = st in ACTIVE and self.scores and g("subtask_name", "") == self.job
        return {"serial": self.serial, "model": MODELS.get(self.serial[:3], "Bambu printer"), "online": self.online(),
                "state": st, "task": g("subtask_name", ""), "layer": g("layer_num", 0) or 0, "layers": g("total_layer_num", 0) or 0,
                "minutes": g("mc_remaining_time", 0) or 0, "pausing": not self.a.dry_run, "geometry": self.geometry,
                "threshold": self.a.model_threshold, "from_layer": self.a.min_layer, "error": self.error,
                "ago": time.time() - self.checked if live else None, "scores": self.scores if live else {},
                "alert": next((e for e in events if live and e["at"] >= self.since - 60), None),
                "camera": bool(self.src and time.time() - self.src.at < 30), "tune": self.tune(), "normal": self.normal,
                "calibrates": self.serial[:3] in PAPER_CAL, "light": self.light(), "busy": self.busy,
                "nozzle": g("nozzle_temper"), "bed": g("bed_temper"), "size": str(g("nozzle_diameter") or "0.4"), "spools": self.spools()}


class Hub:
    def __init__(self, folder):
        self.folder, self.file, self.lock, self.watches = folder, os.path.join(folder, "printers.json"), threading.Lock(), {}
        os.makedirs(folder, exist_ok=True)
        if os.path.exists(self.file):
            with open(self.file) as f: saved = json.load(f)
            for serial, c in saved.items():
                self.watches[serial] = Watch(serial, c["ip"], c["code"], c["pausing"], folder, c.get("tune"))
        self.shelf = jobs.Shelf(folder, self.watches)
        threading.Thread(target=self._follow, daemon=True).start()

    def _save(self):
        tmp = self.file + ".tmp"
        with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:  # holds access codes
            json.dump({s: {"ip": w.ip, "code": w.code, "pausing": not w.a.dry_run, "tune": w.tune()} for s, w in self.watches.items()}, f)
        os.replace(tmp, self.file)

    def _follow(self):
        """Routers hand out new addresses: find an offline printer again by its serial number."""
        while True:
            time.sleep(120)
            try:
                lost = [w for w in list(self.watches.values()) if not w.online()]
                found = scan() if lost else {}
                for w in lost:
                    ip = found.get(w.serial)
                    if ip and ip != w.ip:
                        w.move(ip)
                        with self.lock: self._save()
            except Exception as e:
                print("[scan]", repr(e))

    def found(self):
        return [{"serial": s, "ip": ip, "model": MODELS.get(s[:3], "Bambu printer")} for s, ip in scan().items()
                if s not in self.watches or not self.watches[s].online()]

    def add(self, ip, code):
        try:
            ok = ipaddress.ip_address(ip).is_private
        except ValueError:
            ok = False
        if not ok: raise ValueError("That is not a home network address. It looks like 192.168.1.50.")
        if not re.fullmatch(r"[0-9A-Za-z]{8}", code): raise ValueError("The access code has 8 characters.")
        serial = read_serial(ip)
        if not serial: raise ValueError("No Bambu printer answered at that address. Is it switched on?")
        p = None
        try:
            p = bambu.Printer(ip, code, serial)
            end = time.time() + 10
            while not p.get("gcode_state") and time.time() < end: time.sleep(0.2)
            if not p.get("gcode_state"):
                raise ValueError("The printer did not accept that code. Check it on the printer's screen, and that LAN Only mode is on.")
        except OSError:
            raise ValueError("The printer closed the connection. Try again.")
        finally:
            if p: p.c.disconnect(); p.c.loop_stop()
        with self.lock:
            old = self.watches.get(serial)
            if old: old.stop()
            self.watches[serial] = Watch(serial, ip, code, bool(old and not old.a.dry_run), self.folder, old and old.tune())
            self._save()

    def remove(self, serial):  # keeps the saved failure pictures
        with self.lock:
            self.watches.pop(serial).stop(); self._save()

    def pausing(self, serial, on):
        with self.lock:
            self.watches[serial].a.dry_run = not on; self._save()

    def tune(self, serial, b):
        w = self.watches[serial]; new = {}
        for k, (lo, hi) in TUNE.items():
            if k in b:
                v = type(w.normal[k])(b[k])
                if not lo <= v <= hi: raise ValueError(f"That has to be between {lo} and {hi}.")
                new[k] = v
        if "classifier_pauses" in b: new["classifier_pauses"] = b["classifier_pauses"] is True
        with self.lock:
            for k, v in new.items(): setattr(w.a, k, v)
            self._save()

    def restart(self, serial):
        """Start the watcher again, for a new calibration."""
        with self.lock:
            w = self.watches[serial]
            if w.get("gcode_state") in ACTIVE: raise ValueError("Wait until the print is finished.")
            w.stop(); self.watches[serial] = Watch(serial, w.ip, w.code, not w.a.dry_run, self.folder, w.tune())

    def cal_save(self, serial, on):
        w = self.watches[serial]
        if w.get("gcode_state") in ACTIVE: raise ValueError("Wait until the print is finished.")
        if on: w.cal_save()
        elif os.path.exists(w.a.calib): os.remove(w.a.calib)
        self.restart(serial)

    def history(self):
        return {"prints": sorted(sum((w.prints() for w in list(self.watches.values())), []), key=lambda p: -p["start"])[:200]}

    def choices(self, serial):
        """What the slicing form offers for this printer."""
        w = self.watches[serial]
        if not slicer.available(): return {"slicer": False, "qualities": [], "beds": slicer.PLATES}
        return {"slicer": True, "qualities": slicer.qualities(slicer.machine(w.model, str(w.get("nozzle_diameter") or "0.4"))), "beds": slicer.PLATES}

    def state(self):
        ws = list(self.watches.values()); ev = {w.serial: w.events() for w in ws}
        return {"printers": [w.state(ev[w.serial]) for w in ws],
                "events": sorted(sum(ev.values(), []), key=lambda e: -e["at"])[:60]}


def handler(hub):
    class H(BaseHTTPRequestHandler):
        protocol_version, timeout = "HTTP/1.1", 60

        def log_message(self, *a): pass

        def out(self, body, kind="application/json", code=200, cache="no-store"):
            if kind == "application/json": body = json.dumps(body).encode()
            self.send_response(code)
            for k, v in {"Content-Type": kind, "Content-Length": len(body), "Cache-Control": cache, "X-Content-Type-Options": "nosniff",
                         "X-Frame-Options": "DENY"}.items(): self.send_header(k, str(v))
            self.end_headers(); self.wfile.write(body)

        def ours(self):
            """Refuse unknown host names, so another website cannot point its own domain at this address."""
            host = self.headers.get("Host", "").rsplit(":", 1)[0]
            return "." not in host or host.endswith((".ts.net", ".local", ".lan", ".home.arpa")) or re.fullmatch(r"[\d.]+", host)

        def do_GET(self):
            path = self.path.split("?")[0]
            if not self.ours(): return self.out({"error": "unknown host"}, code=403)
            if path == "/api/state": return self.out(hub.state())
            if path == "/api/scan": return self.out(hub.found())
            if path == "/api/history": return self.out(hub.history())
            if path == "/api/files": return self.out({"files": hub.shelf.list(), "signed_in": bool(hub.shelf.account.token())})
            if m := re.fullmatch(r"/api/choices/(\w+)", path):
                try: return self.out(hub.choices(m[1]))
                except (KeyError, ValueError) as e: return self.out({"error": str(e) if isinstance(e, ValueError) else "That printer is not set up."}, code=400)
            if m := re.fullmatch(r"/api/file/([\w-]+)\.jpg", path):
                try: return self.file(hub.shelf.path(m[1], "print.jpg"), "image/jpeg", "no-cache")
                except ValueError: return self.out({"error": "not found"}, code=404)
            if m := re.fullmatch(r"/api/print/(\w+)/(\d{8}-\d{6})\.jpg", path):
                if m[1] in hub.watches: return self.file(os.path.join(hub.watches[m[1]].folder, "prints", m[2] + ".jpg"), "image/jpeg", "no-cache")
            if m := re.fullmatch(r"/api/cal/(\w+)/(shot|check)([0-2])\.jpg", path):
                w = hub.watches.get(m[1]); pics = w and (w.shots if m[2] == "shot" else w.fit and w.fit[1])
                if pics and int(m[3]) in pics: return self.out(pics[int(m[3])], "image/jpeg")
            if m := re.fullmatch(r"/api/frame/(\w+)", path):
                w = hub.watches.get(m[1])
                if w and w.src:
                    w.src.viewed = time.time()
                    if w.src.jpg and time.time() - w.src.at < 30: return self.out(w.src.jpg, "image/jpeg")
            elif m := re.fullmatch(r"/api/event/(\w+)/(\d{8}-\d{6})\.jpg", path):
                w = hub.watches.get(m[1])
                if w: return self.file(os.path.join(w.a.evidence, m[2] + ".jpg"), "image/jpeg")
            elif path == "/": return self.file(os.path.join(UI, "index.html"), "text/html; charset=utf-8", "no-cache")
            elif m := re.fullmatch(r"/([\w-]+\.(woff2|svg))", path):
                return self.file(os.path.join(UI, m[1]), {"woff2": "font/woff2", "svg": "image/svg+xml"}[m[2]])
            self.out({"error": "not found"}, code=404)

        def file(self, path, kind, cache="max-age=86400"):
            try:
                with open(path, "rb") as f: body = f.read()
            except OSError:
                return self.out({"error": "not found"}, code=404)
            self.out(body, kind, cache=cache)

        def do_POST(self):
            size = int(self.headers.get("Content-Length") or 0)
            path, _, query = self.path.partition("?")
            # like JSON below, a raw file body cannot be sent by another site without permission
            if path == "/api/upload" and self.ours() and self.headers.get("Content-Type") == "application/octet-stream":
                self.close_connection = True
                if not 0 < size <= jobs.MAX: return self.out({"error": "That file is too large. The limit is 500 MB."}, code=400)
                try: return self.out(hub.shelf.upload(urllib.parse.parse_qs(query).get("name", [""])[0], self.rfile, size))
                except ValueError as e: return self.out({"error": str(e)}, code=400)
                except OSError: return
            # a JSON content type cannot be sent by another site's form or script without permission
            if not self.ours() or self.headers.get("Content-Type") != "application/json" or size > 4096:
                self.close_connection = True
                return self.out({"error": "refused"}, code=403)
            try:
                b, done = json.loads(self.rfile.read(size)), {"ok": True}
                if self.path == "/api/add": hub.add(str(b["ip"]).strip(), str(b["code"]).strip())
                elif self.path == "/api/remove": hub.remove(b["serial"])
                elif self.path == "/api/pausing": hub.pausing(b["serial"], b["on"] is True)
                elif self.path == "/api/tune": hub.tune(b["serial"], b)
                elif self.path == "/api/control": hub.watches[b["serial"]].control(b["do"])
                elif self.path == "/api/slice": hub.shelf.slice(str(b["id"]), b)
                elif self.path == "/api/print": hub.shelf.print(str(b["id"]), b["serial"], b.get("clear"))
                elif self.path == "/api/delete": hub.shelf.delete(str(b["id"]))
                elif self.path == "/api/link": done = makerworld.details(str(b["link"]))
                elif self.path == "/api/fetch": done = hub.shelf.from_link(str(b["link"]), int(b["profile"]))
                elif self.path == "/api/account/code": hub.shelf.account.code(str(b["email"]).strip())
                elif self.path == "/api/account/in": hub.shelf.account.sign_in(str(b["email"]).strip(), str(b["code"]).strip())
                elif self.path == "/api/account/out": hub.shelf.account.sign_out()
                elif self.path == "/api/cal/move": hub.watches[b["serial"]].cal_move(int(b["step"]), b.get("clear"))
                elif self.path == "/api/cal/shot": hub.watches[b["serial"]].cal_shot(int(b["step"]))
                elif self.path == "/api/cal/fit": done = hub.watches[b["serial"]].cal_fit(b["points"], b["paper"])
                elif self.path == "/api/cal/save": hub.cal_save(b["serial"], b.get("on") is not False)
                else: return self.out({"error": "not found"}, code=404)
                self.out(done)
            except makerworld.SignIn as e:
                self.out({"error": str(e), "sign_in": True}, code=401)
            except ValueError as e:
                self.out({"error": str(e)}, code=400)
            except OSError as e:
                print("[dashboard]", repr(e)); self.out({"error": "Spoolwatch could not read or write a file. Try again."}, code=500)
            except (KeyError, TypeError, IndexError):
                self.out({"error": "That request does not fit any printer or file here."}, code=400)
    return H


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data"); ap.add_argument("--host", default="127.0.0.1"); ap.add_argument("--port", type=int, default=8778)
    o = ap.parse_args()
    hub = Hub(o.data)
    print(f"[spoolwatch] dashboard on http://{o.host}:{o.port}")
    ThreadingHTTPServer((o.host, o.port), handler(hub)).serve_forever()  # a failed bind exits; Docker restarts it
