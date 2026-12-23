"""LAN access to a Bambu P1S: camera (TLS :6000), MQTT (TLS :8883), FTPS (implicit TLS :990).
Needs LAN Only mode + Developer Mode on the printer (firmware >= 01.08.02 blocks third-party writes otherwise).
Protocol: github.com/Doridian/OpenBambuAPI, ha-bambulab pybambu."""
import ftplib, json, os, socket, ssl, struct, threading, time
import paho.mqtt.client as mqtt


def _insecure_ctx():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE  # printer uses a self-signed cert
    return ctx


class Camera:
    """Yields raw JPEG bytes from the P1S chamber camera (~1280x720, ~0.5-1 fps)."""

    def __init__(self, ip, access_code):
        self.ip, self.code = ip, access_code

    def frames(self):
        auth = struct.pack("<IIII", 0x40, 0x3000, 0, 0) + b"bblp".ljust(32, b"\0") + self.code.encode().ljust(32, b"\0")
        while True:
            try:
                with socket.create_connection((self.ip, 6000), timeout=15) as raw:
                    with _insecure_ctx().wrap_socket(raw, server_hostname=self.ip) as s:
                        s.sendall(auth)
                        while True:
                            size = struct.unpack("<I", _read(s, 16)[:4])[0]
                            jpg = _read(s, size)
                            if jpg[:2] == b"\xff\xd8":
                                yield jpg
            except (OSError, ssl.SSLError) as e:
                print(f"[camera] {e}; reconnecting in 5 s")
                time.sleep(5)


def _read(s, n):
    buf = bytearray()
    while len(buf) < n:
        chunk = s.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("camera stream closed")
        buf += chunk
    return bytes(buf)


class RtspCamera:
    """X1 / H2 / P2S series: RTSPS on :322 (enable LAN liveview). Yields JPEG bytes like Camera."""

    def __init__(self, ip, access_code):
        self.url = f"rtsps://bblp:{access_code}@{ip}:322/streaming/live/1"

    def frames(self):
        import cv2
        while True:
            cap = cv2.VideoCapture(self.url, cv2.CAP_FFMPEG)
            while cap.isOpened():
                ok, f = cap.read()
                if not ok: break
                yield cv2.imencode(".jpg", f)[1].tobytes()
            cap.release(); print("[camera] rtsp dropped; reconnecting in 5 s"); time.sleep(5)


CARD = ("00M", "00W", "03W", "01P", "01S", "030", "039")  # X1, P1 and A1 name files on their card this way, newer models as ftp


class Printer:
    """MQTT status + commands. self.state['print'] holds merged report fields (P1 sends only deltas)."""

    def __init__(self, ip, access_code, serial):
        self.serial, self.state, self.lock = serial, {"print": {}}, threading.Lock()
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.c.username_pw_set("bblp", access_code)
        self.c.tls_set_context(_insecure_ctx())
        self.c.on_connect = lambda c, *_: (c.subscribe(f"device/{serial}/report"), self._send({"pushing": {"sequence_id": "0", "command": "pushall"}}))
        self.c.on_message = self._on_msg
        self.c.connect(ip, 8883, keepalive=60)
        self.c.loop_start()

    def _on_msg(self, _c, _u, msg):
        try:
            data = json.loads(msg.payload)
        except ValueError:
            return
        with self.lock:
            self.state["print"].update(data.get("print", {}))

    def _send(self, payload):
        self.c.publish(f"device/{self.serial}/request", json.dumps(payload), qos=1)

    def get(self, key, default=None):
        with self.lock:
            return self.state["print"].get(key, default)

    def pause(self):
        self._send({"print": {"sequence_id": "0", "command": "pause", "param": ""}})

    def resume(self): self._send({"print": {"sequence_id": "0", "command": "resume", "param": ""}})
    def stop(self): self._send({"print": {"sequence_id": "0", "command": "stop", "param": ""}})
    def gcode(self, *lines): self._send({"print": {"sequence_id": "0", "command": "gcode_line", "param": "\n".join(lines) + "\n"}})

    def start(self, name, plate, slots):
        """Print /<name>.gcode.3mf from the printer's card. slots: AMS slot per filament in the file, -1 for unused;
        None prints from the spool holder. Needs Developer Mode on recent firmware."""
        with self.lock:
            for k in ("command", "result", "reason"): self.state["print"].pop(k, None)
        self._send({"print": {"sequence_id": "0", "command": "project_file", "param": f"Metadata/plate_{plate}.gcode",
                              "url": f"{'file:///sdcard' if self.serial[:3] in CARD else 'ftp://'}/{name}.gcode.3mf", "subtask_name": name, "bed_type": "auto", "timelapse": False,
                              "bed_leveling": True, "auto_bed_leveling": 1, "flow_cali": True, "extrude_cali_flag": 1,
                              "vibration_cali": True, "layer_inspect": False, "use_ams": slots is not None, "ams_mapping": slots or [0],
                              "profile_id": "0", "project_id": "0", "subtask_id": "0", "task_id": "0"}})

    def light(self, on=True):  # chamber LED on = stable lighting for the detector
        self._send({"system": {"sequence_id": "0", "command": "ledctrl", "led_node": "chamber_light",
                               "led_mode": "on" if on else "off", "led_on_time": 500, "led_off_time": 500,
                               "loop_times": 0, "interval_time": 0}})


class _ImplicitFTPS(ftplib.FTP_TLS):
    """Implicit TLS on :990 plus TLS session reuse on the data channel (the printer refuses without it)."""

    def __init__(self, *a, **kw):
        super().__init__(*a, context=_insecure_ctx(), **kw)
        self._sock = None

    @property
    def sock(self):
        return self._sock

    @sock.setter
    def sock(self, value):
        if value is not None and not isinstance(value, ssl.SSLSocket):
            value = self.context.wrap_socket(value, server_hostname=self.host)
        self._sock = value

    def ntransfercmd(self, cmd, rest=None):
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if self._prot_p:
            conn = self.context.wrap_socket(conn, server_hostname=self.host, session=self.sock.session)
        return conn, size


def _ftp(ip, access_code):
    ftp = _ImplicitFTPS()
    ftp.connect(ip, 990, timeout=30)
    ftp.login("bblp", access_code)
    ftp.prot_p()
    return ftp


def upload(ip, access_code, path, name):
    """Put a file on the printer's card and check that all of it arrived."""
    ftp = _ftp(ip, access_code)
    try:
        with open(path, "rb") as f, ftp.transfercmd(f"STOR /{name}") as conn:
            while chunk := f.read(1 << 16): conn.sendall(chunk)
        ftp.voidresp(); ftp.voidcmd("TYPE I")
        if ftp.size(f"/{name}") != os.path.getsize(path): raise OSError("the printer's card did not take the whole file")
    finally:
        ftp.close()


def fetch_job_file(ip, access_code, name, dest):
    """Download <name>.gcode.3mf (or .3mf / .gcode) from the printer's SD card. Returns dest or None."""
    ftp = _ftp(ip, access_code)
    try:
        for folder in ("/", "/cache/", "/model/"):  # shortcut: guessed folders; list the SD card once if none match
            try:
                files = ftp.nlst(folder)
            except ftplib.error_perm:
                continue
            for f in files:
                base = f.rsplit("/", 1)[-1]
                if base.startswith(name) and base.endswith((".3mf", ".gcode")):
                    with open(dest, "wb") as out:
                        ftp.retrbinary(f"RETR {folder.rstrip('/')}/{base}", out.write)
                    return dest
        return None
    finally:
        ftp.quit()
