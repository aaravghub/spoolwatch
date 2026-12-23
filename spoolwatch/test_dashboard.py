"""Drives the dashboard over HTTP with a fake printer: add, idle, print, failure, pause, settings, calibration, files, restart.
With Bambu Studio installed (the dashboard image) it slices for real; elsewhere the slicer is faked.
    python test_dashboard.py [good.jpg bad.jpg] [--serve PORT]"""
import json, os, struct, sys, tempfile, threading, time, urllib.error, urllib.request, zipfile
from http.server import ThreadingHTTPServer
import bambu, dashboard, jobs, slicer

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "img", "field")
GOOD, BAD = (open(os.path.join(ROOT, f), "rb").read() for f in ("good-00.jpg", "paste-00.jpg"))
SERIALS = {"10.0.0.8": "039TEST00000001", "10.0.0.9": "01PTEST00000002"}
PLA = {"tray_type": "PLA", "tray_info_idx": "GFA00", "tray_color": "00AE42FF"}
sim = {s: {"gcode_state": "IDLE", "layer_num": 0, "nozzle_diameter": "0.4", "nozzle_temper": 24.0, "bed_temper": 23.0, "lights_report": [{"node": "chamber_light", "mode": "on"}],
           "vt_tray": {"tray_type": "PLA", "tray_info_idx": "GFA05", "tray_color": "0086D6FF"}} for s in SERIALS.values()}
sim["01PTEST00000002"]["ams"] = {"ams": [{"id": "0", "tray": [{"id": "0", **PLA}, {"id": "1"}, {"id": "2", **PLA, "tray_color": "FF9016FF"}]}]}
moves, cards = [], []
picture = {s: GOOD for s in SERIALS.values()}
opened = {ip: 0 for ip in SERIALS}


class FakePrinter:
    def __init__(self, ip, code, serial):
        self.serial, self.ok, self.c = serial, code == "12345678", self
    def get(self, k, d=None): return sim[self.serial].get(k, d) if self.ok else d
    def pause(self): sim[self.serial]["gcode_state"] = "PAUSE"
    def light(self, on=True): pass
    def resume(self): sim[self.serial]["gcode_state"] = "RUNNING"
    def stop(self): sim[self.serial]["gcode_state"] = "FAILED"
    def gcode(self, *lines): moves.append(lines)
    def start(self, name, plate, slots): moves.append((name, plate, slots)); sim[self.serial].update(gcode_state="PREPARE", subtask_name=name, layer_num=0)
    def is_connected(self): return self.ok
    def disconnect(self): pass
    loop_stop = disconnect


class FakeCamera:
    def __init__(self, ip, code): self.ip = ip
    def frames(self):
        opened[self.ip] += 1
        while True: time.sleep(0.05); yield picture[SERIALS[self.ip]]


def cube(s=30.0):
    v = [(x * s, y * s, z * s) for z in (0, 1) for y in (0, 1) for x in (0, 1)]; f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return b"\0" * 80 + struct.pack("<I", 12) + b"".join(struct.pack("<12f", 0, 0, 0, *v[a], *v[b], *v[c]) + b"\0\0" for q in f for a, b, c in (q[:3], (q[0], q[2], q[3])))


def fake_slice(src, info, dest, *a, **k):
    if k["scale"] > 500: raise ValueError("The slicer refused it: too big")
    with zipfile.ZipFile(dest, "w") as z:
        z.writestr("Metadata/plate_1.gcode", "; total layer number: 100\nM83\n" + "".join(f"G1 Z{i * .2:.1f}\nG1 X100 Y100\nG1 X120 Y100 E1\nG1 X120 Y120 E1\nG1 X100 Y120 E1\nG1 X100 Y100 E1\n" for i in range(1, 101)))
        z.writestr("Metadata/slice_info.config", '<plate><metadata key="index" value="1"/><metadata key="prediction" value="900"/><metadata key="weight" value="3.7"/><filament id="1" /></plate>')
    return slicer.result(dest)


if not slicer.available():
    slicer.available, slicer.slice_file = lambda: True, fake_slice
    slicer.machine, slicer.qualities = lambda *a: "m", lambda m: [{"id": "q", "name": "0.20mm Standard", "default": True}, {"id": "s", "name": "0.20mm Strength", "default": False}]
bambu.Printer, bambu.Camera = FakePrinter, FakeCamera
bambu.upload = lambda ip, code, path, name: cards.append((ip, name, os.path.getsize(path)))
dashboard.port_open = lambda *a: True
dashboard.read_serial = SERIALS.get
dashboard.scan = lambda: {s: ip for ip, s in SERIALS.items()}


def main(port=0):
    tmp = tempfile.mkdtemp(); hub = dashboard.Hub(tmp)
    srv = ThreadingHTTPServer(("127.0.0.1", port), dashboard.handler(hub)); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"

    def call(path, body=None, raw=False, **h):
        r = urllib.request.Request(base + path, body if raw or body is None else json.dumps(body).encode(), {"Content-Type": "application/octet-stream" if raw else "application/json", **h})
        try:
            with urllib.request.urlopen(r) as x: return x.status, x.read()
        except urllib.error.HTTPError as e: return e.code, e.read()
    state = lambda i=0: json.loads(call("/api/state")[1])["printers"][i]

    def until(f, what, t=40):
        end = time.time() + t
        while time.time() < end:
            if f(): return
            time.sleep(0.1)
        raise AssertionError(f"timed out: {what}: {state()}")

    a1, p1s = SERIALS.values()
    assert len(json.loads(call("/api/scan")[1])) == 2
    assert call("/api/add", {"ip": "8.8.8.8", "code": "12345678"})[0] == 400
    assert call("/api/add", {"ip": "10.0.0.8", "code": "x"})[0] == 400
    assert call("/api/add", {"ip": "10.0.0.8", "code": "12345678"}, **{"Content-Type": "text/plain"})[0] == 403
    assert call("/api/state", Host="evil.example")[0] == 403
    assert call("/..%2fprinters.json")[0] == 404 and call("/api/event/x/20260101-000000.jpg")[0] == 404
    for ip in SERIALS: assert call("/api/add", {"ip": ip, "code": "12345678"})[0] == 200
    assert b"12345678" not in call("/api/state")[1], "access code leaked"
    print("PASS setup: found, checked and added without a serial number; bad requests refused")
    if port: return hub, a1, p1s

    until(lambda: hub.watches[a1].src, "source"); w = hub.watches[a1]; w.a.poll = w.a.idle_poll = 0.05
    time.sleep(1); assert opened["10.0.0.8"] == 0, "camera opened while idle and nobody looking"
    call(f"/api/frame/{a1}"); until(lambda: call(f"/api/frame/{a1}")[1] == GOOD, "live view while idle")
    time.sleep(5)  # the first idle wait still used the 5 s poll
    sim[a1].update(gcode_state="RUNNING", layer_num=5, total_layer_num=40, subtask_name="cube")
    until(lambda: "5" in state()["scores"], "print picked up by itself")
    assert not state()["alert"]; print("PASS print start picked up by itself, good frames not flagged")
    picture[a1] = BAD; until(lambda: state()["alert"], "failure seen")
    time.sleep(1); s = json.loads(call("/api/state")[1]); assert len(s["events"]) == 1, "one failure, one record"
    assert sim[a1]["gcode_state"] == "RUNNING" and not s["events"][0]["paused"], "watch-only must not pause"
    assert call(f"/api/event/{a1}/{s['events'][0]['id']}.jpg")[1][:2] == b"\xff\xd8"
    print("PASS failure recorded with its picture, print left running:", s["events"][0]["reasons"])
    assert call("/api/pausing", {"serial": a1, "on": True})[0] == 200
    until(lambda: sim[a1]["gcode_state"] == "PAUSE", "print paused"); print("PASS pausing on: print paused")
    again = dashboard.Hub(tmp); assert set(again.watches) == {a1, p1s} and not again.watches[a1].a.dry_run and again.watches[p1s].a.dry_run
    print("PASS restart keeps printers and settings")

    sim[a1]["gcode_state"] = "FINISH"; until(lambda: any(p["result"] == "Finished" for p in json.loads(call("/api/history")[1])["prints"]), "print kept in the history")
    old = json.loads(call("/api/history")[1])["prints"][0]
    assert old["task"] == "cube" and old["scores"]["5"] > .9 and call(f"/api/print/{a1}/{old['id']}.jpg")[1][:2] == b"\xff\xd8"; print("PASS history: print, score and picture kept")

    assert call("/api/tune", {"serial": a1, "model_threshold": .99, "strikes": 5})[0] == 200 and w.a.strikes == 5
    assert call("/api/tune", {"serial": a1, "strikes": 0})[0] == 400 and call("/api/tune", {"serial": a1, "dry_run": False, "model": "/etc/passwd"})[0] == 200 and w.a.model != "/etc/passwd"
    assert dashboard.Hub(tmp).watches[a1].a.model_threshold == .99
    sim[a1]["gcode_state"] = "RUNNING"; time.sleep(.6); assert sim[a1]["gcode_state"] == "RUNNING", "97% must not pause at a 99% limit"
    assert call("/api/control", {"serial": a1, "do": "stop"})[0] == 200 and call("/api/control", {"serial": a1, "do": "resume"})[0] == 400
    print("PASS sensitivity: applies live, survives a restart, only allowed settings; print controls")

    assert call("/api/cal/move", {"serial": a1, "step": 0, "clear": True})[0] == 400, "a bed-slinger has no such calibration"
    assert call("/api/cal/move", {"serial": p1s, "step": 0})[0] == 400 and not moves, "must not move before the plate is confirmed empty"
    import cv2, numpy as np
    picture[p1s] = cv2.imencode(".jpg", cv2.resize(cv2.imdecode(np.frombuffer(GOOD, np.uint8), 1), (1280, 720)))[1].tobytes()  # the P1S picture size
    call(f"/api/frame/{p1s}"); until(lambda: call(f"/api/frame/{p1s}")[0] == 200, "camera")
    from test_calibration import corners
    for i in range(3):
        assert call("/api/cal/move", {"serial": p1s, "step": i, "clear": True})[0] == 200; call(f"/api/frame/{p1s}"); time.sleep(.3)
        assert call("/api/cal/shot", {"serial": p1s, "step": i})[0] == 200
    assert "G28" in moves[0] and "G28" not in moves[1]
    assert call("/api/cal/fit", {"serial": p1s, "points": [[None] * 4] * 3, "paper": "letter"})[0] == 400
    c, b = call("/api/cal/fit", {"serial": p1s, "points": corners(), "paper": "letter"}); assert c == 200 and json.loads(b)["error"] < 2, b
    assert call(f"/api/cal/{p1s}/check1.jpg")[1][:2] == b"\xff\xd8" and not hub.watches[p1s].geometry
    assert call("/api/cal/save", {"serial": p1s})[0] == 200 and hub.watches[p1s].geometry
    until(lambda: call("/api/cal/save", {"serial": p1s, "on": False})[0] == 200, "calibration removed")  # Windows: not while the watcher reads it
    assert not hub.watches[p1s].geometry; print("PASS calibration from the page")

    up = lambda name, body: call("/api/upload?name=" + name, body, raw=True)
    assert up("notes.txt", b"x")[0] == 400 and up("a.3mf", b"not a zip")[0] == 400 and not os.listdir(os.path.join(tmp, "files")), "bad files leave nothing behind"
    assert call("/api/upload?name=a.stl", cube(), raw=True, Host="evil.example")[0] == 403
    f = json.loads(up("..%2F..%2FMy%20cube%20%C3%A9.stl", cube())[1]); fid = f["id"]; assert os.path.dirname(f["name"]) == ""
    file = lambda: next(x for x in json.loads(call("/api/files")[1])["files"] if x["id"] == fid)
    until(lambda: hub.watches[p1s].online(), "p1s back")
    job = {"id": fid, "serial": p1s, "spools": [2], "plate": 1, "supports": True, "turn": True}
    assert call("/api/slice", {**job, "spools": [1]})[0] == 400, "empty slot"
    assert call("/api/slice", {**job, "id": "../../printers"})[0] == 400
    assert call("/api/print", {"id": fid, "serial": p1s, "clear": True})[0] == 400, "not sliced yet"
    call("/api/slice", {**job, "scale": 1000}); until(lambda: file()["error"], "too big is reported", 90)
    assert call("/api/slice", job)[0] == 200; until(lambda: file()["status"] == "sliced", "sliced", 90)
    r = file()["ready"]; assert r["layers"] >= 95 and r["minutes"] > 0 and r["used"] == [0], r
    assert call(f"/api/file/{fid}.jpg")[1][:2] == b"\xff\xd8"; print("PASS upload and slice:", r["minutes"], "min,", r["grams"], "g,", r["layers"], "layers")
    assert call("/api/print", {"id": fid, "serial": p1s})[0] == 400 and not cards, "must not print before the plate is confirmed empty"
    assert call("/api/print", {"id": fid, "serial": a1, "clear": True})[0] == 400, "sliced for the other printer"
    sim[p1s]["gcode_state"] = "RUNNING"; assert call("/api/print", {"id": fid, "serial": p1s, "clear": True})[0] == 400, "busy"
    sim[p1s]["gcode_state"] = "IDLE"; tray = sim[p1s]["ams"]["ams"][0]["tray"]; tray[2]["tray_type"] = "PETG"
    assert call("/api/print", {"id": fid, "serial": p1s, "clear": True})[0] == 400, "filament changed"
    tray[2]["tray_type"] = "PLA"; assert call("/api/print", {"id": fid, "serial": p1s, "clear": True})[0] == 200
    until(lambda: file().get("printed"), "print started"); name, plate, slots = moves[-1]
    assert slots == [2] and cards[-1][1] == name + ".gcode.3mf" and name.isascii() and " " not in name; print("PASS print sent:", name, slots)
    assert call("/api/link", {"link": "https://example.com/models/1"})[0] == 400
    assert call("/api/delete", {"id": fid})[0] == 200 and not json.loads(call("/api/files")[1])["files"]
    assert call("/api/remove", {"serial": a1})[0] == 200 and w.stopped
    assert a1 not in json.load(open(os.path.join(tmp, "printers.json"))); print("ALL PASS")


if __name__ == "__main__":
    if "--serve" in sys.argv:  # look at the page with a finished-looking print and a failure
        hub, a1, p1s = main(int(sys.argv[-1]))
        sim[p1s].update(gcode_state="RUNNING", layer_num=3, total_layer_num=180, subtask_name="Bracket_v4", mc_remaining_time=134)
        sim[a1].update(gcode_state="RUNNING", layer_num=3, total_layer_num=90, subtask_name="Planter", mc_remaining_time=41)
        for i in range(3, 80):
            time.sleep(1)
            for s in (a1, p1s): sim[s]["layer_num"] = i
            if i == 25: picture[a1] = BAD
        time.sleep(3600)
    main()
