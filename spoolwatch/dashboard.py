"""Spoolwatch dashboard: one always-on process that watches every printer you add and serves a web page.
Finds Bambu printers on the network, so setup is typing each printer's access code into the page.
    python dashboard.py --data data --host 127.0.0.1 --port 8778
There is no login: bind it to a trusted address only (a Tailscale or home LAN address), never the internet.
"""
import argparse, glob, ipaddress, json, os, re, socket, ssl, threading, time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cv2
import numpy as np
import bambu, monitor

UI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui")
MODELS = {"00M": "X1 Carbon", "00W": "X1", "03W": "X1E", "01S": "P1P", "01P": "P1S", "22E": "P2S",
          "030": "A1 mini", "039": "A1", "093": "H2S", "094": "H2D"}
BEDSLINGERS = ("030", "039")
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

    def __init__(self, serial, ip, code, pausing, folder):
        self.serial, self.ip, self.code, self.src, self.stopped = serial, ip, code, None, False
        self.error, self.checked, self.scores, self.job, self.since = "", 0, {}, None, 0
        calib = os.path.join(folder, serial, "calib.json")
        self.geometry = serial[:3] not in BEDSLINGERS and os.path.exists(calib)
        self.a = monitor.parse(["--source", "direct", "--ip", ip, "--code", code, "--serial", serial, "--calib", calib,
                                "--evidence", os.path.join(folder, serial, "evidence"), "--idle-poll", "5"]
                               + ([] if self.geometry else ["--classifier-only"]))
        self.a.dry_run = not pausing
        threading.Thread(target=self._run, daemon=True).start()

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
                "camera": bool(self.src and time.time() - self.src.at < 30)}


class Hub:
    def __init__(self, folder):
        self.folder, self.file, self.lock, self.watches = folder, os.path.join(folder, "printers.json"), threading.Lock(), {}
        os.makedirs(folder, exist_ok=True)
        if os.path.exists(self.file):
            with open(self.file) as f: saved = json.load(f)
            for serial, c in saved.items():
                self.watches[serial] = Watch(serial, c["ip"], c["code"], c["pausing"], folder)
        threading.Thread(target=self._follow, daemon=True).start()

    def _save(self):
        tmp = self.file + ".tmp"
        with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:  # holds access codes
            json.dump({s: {"ip": w.ip, "code": w.code, "pausing": not w.a.dry_run} for s, w in self.watches.items()}, f)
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
            self.watches[serial] = Watch(serial, ip, code, bool(old and not old.a.dry_run), self.folder)
            self._save()

    def remove(self, serial):  # keeps the saved failure pictures
        with self.lock:
            self.watches.pop(serial).stop(); self._save()

    def pausing(self, serial, on):
        with self.lock:
            self.watches[serial].a.dry_run = not on; self._save()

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
            # a JSON content type cannot be sent by another site's form or script without permission
            if not self.ours() or self.headers.get("Content-Type") != "application/json" or size > 4096:
                self.close_connection = True
                return self.out({"error": "refused"}, code=403)
            try:
                b = json.loads(self.rfile.read(size))
                if self.path == "/api/add": hub.add(str(b["ip"]).strip(), str(b["code"]).strip())
                elif self.path == "/api/remove": hub.remove(b["serial"])
                elif self.path == "/api/pausing": hub.pausing(b["serial"], b["on"] is True)
                else: return self.out({"error": "not found"}, code=404)
                self.out({"ok": True})
            except ValueError as e:
                self.out({"error": str(e)}, code=400)
            except (KeyError, TypeError):
                self.out({"error": "That printer is not set up."}, code=400)
    return H


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data"); ap.add_argument("--host", default="127.0.0.1"); ap.add_argument("--port", type=int, default=8778)
    o = ap.parse_args()
    hub = Hub(o.data)
    print(f"[spoolwatch] dashboard on http://{o.host}:{o.port}")
    ThreadingHTTPServer((o.host, o.port), handler(hub)).serve_forever()  # a failed bind exits; Docker restarts it
