"""The dashboard's file shelf: upload or fetch a model, slice it for one of your printers, look at it, print it."""
import json, os, re, secrets, shutil, threading, time
import bambu, makerworld, slicer

MAX = 500 << 20
ACTIVE = ("RUNNING", "PREPARE", "PAUSE", "SLICING")


class Shelf:
    def __init__(self, folder, watches):
        self.folder, self.watches, self.one = os.path.join(folder, "files"), watches, threading.Semaphore(1)
        self.lock, self.account = threading.RLock(), makerworld.Account(folder)
        os.makedirs(self.folder, exist_ok=True)
        for m in self.list():  # a restart ends whatever was running
            if m["status"] in ("slicing", "sending"): self._set(m["id"], status="new" if m["status"] == "slicing" else "sliced", error="Spoolwatch restarted. Try again.")

    def path(self, fid, *name):
        if not re.fullmatch(r"\d{8}-\d{6}-[0-9a-f]{4}", fid): raise ValueError("Unknown file.")
        return os.path.join(self.folder, fid, *name)

    def get(self, fid):
        try:
            with self.lock, open(self.path(fid, "meta.json"), encoding="utf-8") as f: return json.load(f)  # Windows cannot replace a file being read
        except OSError:
            raise ValueError("That file is gone.")

    def list(self):
        out = []
        for d in sorted(os.listdir(self.folder), reverse=True):
            try: out.append(self.get(d))
            except ValueError: continue
        return out

    def _set(self, fid, **k):
        with self.lock:
            p = self.path(fid, "meta.json")
            m = {**(self.get(fid) if os.path.exists(p) else {}), **k}
            with open(p + ".tmp", "w", encoding="utf-8") as f: json.dump(m, f)
            os.replace(p + ".tmp", p)
        return m

    def _new(self, name, fill, **k):
        name = re.sub(r"[\x00-\x1f/\\]", " ", name).strip()[-120:]
        ext = os.path.splitext(name)[1].lower()
        if ext not in slicer.KINDS: raise ValueError("Spoolwatch takes STL, STEP, OBJ and 3MF files.")
        if shutil.disk_usage(self.folder).free < 3 << 30: raise ValueError("The Spoolwatch machine is almost out of space. Delete some files first.")
        fid = time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(2); os.makedirs(self.path(fid))
        try:
            src = self.path(fid, "source" + ext); fill(src)
            return self._set(fid, id=fid, name=os.path.splitext(name)[0].removesuffix(".gcode"), ext=ext, size=os.path.getsize(src),
                             status="new", error="", at=time.time(), info=slicer.inspect(src), **k)
        except BaseException:
            shutil.rmtree(self.path(fid), ignore_errors=True); raise

    def upload(self, name, stream, size):
        def fill(p):
            left = size
            with open(p, "wb") as f:
                while left:
                    chunk = stream.read(min(left, 1 << 16))
                    if not chunk: raise ValueError("The upload stopped early. Try again.")
                    f.write(chunk); left -= len(chunk)
        return self._new(name, fill)

    def from_link(self, link, instance):
        d = makerworld.details(link)
        if instance not in [p["id"] for p in d["profiles"]]: raise ValueError("Pick one of the print profiles.")
        return self._new(d["title"][:110] + ".3mf", lambda p: self.account.download(instance, p), cover=d["cover"], by=d["by"], link=f"https://makerworld.com/en/models/{d['design']}")

    def delete(self, fid):
        if self.get(fid)["status"] in ("slicing", "sending"): raise ValueError("Wait until it is finished.")
        shutil.rmtree(self.path(fid))

    def _spools(self, w, info, picked):
        """One loaded spool per filament in the file."""
        have = {s["slot"]: s for s in w.spools()}
        need = max(1, len(info["filaments"]))
        if not isinstance(picked, list) or len(picked) != need: raise ValueError("Pick a filament.")
        if any(p not in have for p in picked): raise ValueError("That filament is not loaded any more. Pick again.")
        return [have[p] for p in picked]

    def slice(self, fid, b):
        m, w = self.get(fid), self.watches[b["serial"]]; info = m["info"]
        if m["status"] in ("slicing", "sending"): raise ValueError("It is already being worked on.")
        spools = self._spools(w, info, b.get("spools")); nozzle = str(w.get("nozzle_diameter") or "0.4")
        plate = int(b.get("plate") or 1)
        if plate not in info["plates"]: raise ValueError("That plate is not in the file.")
        o = {"bed": b.get("bed") or slicer.PLATES[0], "quality": b.get("quality") or None, "turn": b.get("turn") is True,
             "infill": None if b.get("infill") in (None, "") else min(100, max(0, int(b["infill"]))),
             "supports": b["supports"] if isinstance(b.get("supports"), bool) else None, "scale": min(1000, max(1, float(b.get("scale") or 100)))}
        if info["kind"] == "sliced":
            if info["printer"] != w.model or info["nozzle"] != nozzle:
                raise ValueError(f"This file was sliced for a {info['printer'] or 'different printer'} with a {info['nozzle']} mm nozzle and has no 3D model left in it, so it only prints there.")
        elif not slicer.available(): raise ValueError("This install has no slicer. Use the dashboard image from docker-compose.yml.")
        self._set(fid, status="slicing", error="", ready=None, picked=b)
        threading.Thread(target=self._slice, args=(fid, m, info, w, nozzle, spools, plate, o), daemon=True).start()

    def _slice(self, fid, m, info, w, nozzle, spools, plate, o):
        with self.one:
            try:
                src, out = self.path(fid, "source" + m["ext"]), self.path(fid, "print.gcode.3mf")
                if info["kind"] == "sliced": shutil.copyfile(src, out); r = slicer.result(out, plate)
                else: r = slicer.slice_file(src, info, out, w.model, nozzle, spools, plate, **o)
                slicer.picture(out, r["plate"], self.path(fid, "print.jpg"))
                colours = {spools[i]["slot"] for i in r["used"] if i < len(spools)}
                if len(r["used"]) > 1 and any(s == 254 for s in colours):
                    raise ValueError("This design uses more than one filament. That needs an AMS, and the spool holder feeds only one.")
                self._set(fid, status="sliced", ready={**r, "serial": w.serial, "nozzle": nozzle, "slots": [s["slot"] for s in spools],
                                                       "types": [s["type"] for s in spools], "bed": o["bed"], "at": time.time()})
            except Exception as e:
                print("[slice]", repr(e))
                self._set(fid, status="new", error=str(e) if isinstance(e, ValueError) else "Slicing failed. The file may be damaged.")

    def print(self, fid, serial, clear):
        m, w = self.get(fid), self.watches[serial]; r = m.get("ready")
        if m["status"] != "sliced" or not r or r["serial"] != serial: raise ValueError("Slice it for this printer first.")
        if clear is not True: raise ValueError("Check that the plate is empty first.")
        have = {s["slot"]: s["type"] for s in w.spools()}
        if any(have.get(r["slots"][i]) != r["types"][i] for i in r["used"] if i < len(r["slots"])): raise ValueError("The filament has been changed since slicing. Slice it again.")
        if str(w.get("nozzle_diameter") or "0.4") != r["nozzle"]: raise ValueError("The nozzle has been changed since slicing. Slice it again.")
        with w.sending:
            if not w.online(): raise ValueError("The printer is not reachable.")
            if w.busy or w.get("gcode_state") in ACTIVE: raise ValueError("The printer is busy.")
            w.busy = True
        self._set(fid, status="sending", error="")
        threading.Thread(target=self._print, args=(fid, m, w, r), daemon=True).start()

    def _print(self, fid, m, w, r):
        try:
            # letters the card and the printer both take; the suffix keeps files already on the card safe
            name = (re.sub(r"[^A-Za-z0-9._-]+", "_", m["name"]).strip("._")[:40] or "print") + "_" + fid[-4:]
            try: bambu.upload(w.ip, w.code, self.path(fid, "print.gcode.3mf"), name + ".gcode.3mf")
            except Exception as e:
                print("[upload]", repr(e)); raise ValueError("The file did not reach the printer. Is there a card in it?")
            holder = any(r["slots"][i] == 254 for i in r["used"] if i < len(r["slots"]))
            slots = None if holder else [s if i in r["used"] else -1 for i, s in enumerate(r["slots"])]
            w.src.p.start(name, r["plate"], slots); end = time.time() + 45
            while time.time() < end:
                if w.get("gcode_state") in ACTIVE and w.get("subtask_name") == name:
                    self._set(fid, status="sliced", printed=time.time()); return
                if w.get("command") == "project_file" and str(w.get("result", "")).lower() == "fail": break
                time.sleep(.5)
            why = w.get("reason") if w.get("command") == "project_file" else ""
            raise ValueError(f"The printer did not start{': ' + str(why) if why else ''}. Developer Mode has to be on. Look at the printer's screen before you try again.")
        except Exception as e:
            print("[print]", repr(e)); self._set(fid, status="sliced", error=str(e) if isinstance(e, ValueError) else "Sending failed. Try again.")
        finally:
            w.busy = False
