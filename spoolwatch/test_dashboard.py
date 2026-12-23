"""Drives the dashboard over HTTP with a fake printer: add, idle, print, failure, pause, restart.
    python test_dashboard.py [good.jpg bad.jpg] [--serve PORT]"""
import json, os, sys, tempfile, threading, time, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
import bambu, dashboard

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "img", "field")
GOOD, BAD = (open(os.path.join(ROOT, f), "rb").read() for f in ("good-00.jpg", "paste-00.jpg"))
SERIALS = {"10.0.0.8": "039TEST00000001", "10.0.0.9": "01PTEST00000002"}
sim = {s: {"gcode_state": "IDLE", "layer_num": 0} for s in SERIALS.values()}
picture = {s: GOOD for s in SERIALS.values()}
opened = {ip: 0 for ip in SERIALS}


class FakePrinter:
    def __init__(self, ip, code, serial):
        self.serial, self.ok, self.c = serial, code == "12345678", self
    def get(self, k, d=None): return sim[self.serial].get(k, d) if self.ok else d
    def pause(self): sim[self.serial]["gcode_state"] = "PAUSE"
    def light(self, on=True): pass
    def is_connected(self): return self.ok
    def disconnect(self): pass
    loop_stop = disconnect


class FakeCamera:
    def __init__(self, ip, code): self.ip = ip
    def frames(self):
        opened[self.ip] += 1
        while True: time.sleep(0.05); yield picture[SERIALS[self.ip]]


bambu.Printer, bambu.Camera = FakePrinter, FakeCamera
dashboard.port_open = lambda *a: True
dashboard.read_serial = SERIALS.get
dashboard.scan = lambda: {s: ip for ip, s in SERIALS.items()}


def main(port=0):
    tmp = tempfile.mkdtemp(); hub = dashboard.Hub(tmp)
    srv = ThreadingHTTPServer(("127.0.0.1", port), dashboard.handler(hub)); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"

    def call(path, body=None, **h):
        r = urllib.request.Request(base + path, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json", **h})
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
