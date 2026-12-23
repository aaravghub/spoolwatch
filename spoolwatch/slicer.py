"""Slices STL, STEP, OBJ and 3MF files with Bambu Studio's command line and Bambu's own printer profiles.
Model files come from the internet, so everything that parses one runs in a child process as an unprivileged user,
in a temporary folder, with none of this process's environment."""
import functools, json, os, re, shutil, subprocess, sys, tempfile, zipfile

ROOT = os.environ.get("SPOOLWATCH_SLICER", "/opt/bambu")
PLATES = ["Textured PEI Plate", "High Temp Plate", "Cool Plate", "Engineering Plate"]
KINDS = (".stl", ".step", ".stp", ".obj", ".3mf")
MAX_UNPACKED = 2 << 30


def available():
    return os.path.exists(os.path.join(ROOT, "bin", "bambu-studio"))

# ---------------- Bambu's profiles ----------------

@functools.lru_cache(None)
def _index():
    out = {}
    for kind in ("machine", "process", "filament"):
        for folder, _, files in os.walk(os.path.join(ROOT, "resources", "profiles", "BBL", kind)):
            for f in files:
                if f.endswith(".json"):
                    with open(os.path.join(folder, f), encoding="utf-8") as fh: j = json.load(fh)
                    out[kind, j.get("name", f[:-5])] = j
    return out


def profile(kind, name):
    """A profile with everything it inherits filled in: the command line does not resolve that itself."""
    j = _index()[kind, name]
    out = profile(kind, j["inherits"]) if j.get("inherits") else {}
    for i in j.get("include") or []:
        out.update({k: v for k, v in profile(kind, i).items() if k not in ("name", "type")})
    out.update(j); out.pop("inherits", None); out.pop("include", None); out["from"] = "system"
    return out


def machine(model, nozzle):
    name = f"Bambu Lab {model} {nozzle} nozzle"
    if ("machine", name) not in _index(): raise ValueError(f"There is no slicing profile for the {model} with a {nozzle} mm nozzle.")
    return name


@functools.lru_cache(None)
def fitting(kind, mach):
    """{profile name: profile} for the ones Bambu offers on this machine."""
    out = {}
    for k, name in _index():
        if k == kind:
            try: p = profile(kind, name)
            except KeyError: continue  # a few shipped profiles inherit from one that is missing
            if p.get("instantiation") == "true" and mach in p.get("compatible_printers", []): out[name] = p
    return out


def qualities(mach):
    names = sorted(fitting("process", mach)); default = profile("machine", mach)["default_print_profile"]
    return [{"id": n, "name": n.split(" @")[0], "default": n == default} for n in names]


def filament(mach, idx, kind):
    """The profile for a loaded spool: by Bambu's filament number, else the generic one for its material."""
    fits = fitting("filament", mach)
    for name, p in fits.items():
        if idx and p.get("filament_id") == idx: return name
    for name in sorted(fits, key=len):
        if name.split(" @")[0] == f"Generic {kind}": return name
    raise ValueError(f"There is no {kind or 'unknown'} profile for this printer. Set the filament type on the printer first.")

# ---------------- files ----------------

def inspect(path):
    """What is in the file: {'kind': 'model' | 'project' | 'sliced', ...}. 'sliced' has no 3D model left to slice again."""
    if not path.lower().endswith(".3mf"): return {"kind": "model", "filaments": [], "plates": [1], "printer": ""}
    try:
        with zipfile.ZipFile(path) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_UNPACKED: raise ValueError("That file is too large once unpacked.")
            names = z.namelist()
            mesh = any(b"<vertex " in z.read(n) for n in names if n.endswith(".model"))
            sliced = sorted(int(m[1]) for n in names if (m := re.fullmatch(r"Metadata/plate_(\d+)\.gcode", n)))
            if "Metadata/project_settings.config" not in names:
                if not mesh: raise ValueError("There is no 3D model in that file.")
                return {"kind": "model", "filaments": [], "plates": [1], "printer": ""}
            s = json.loads(z.read("Metadata/project_settings.config"))
            info = z.read("Metadata/slice_info.config").decode("utf-8", "ignore") if "Metadata/slice_info.config" in names else ""
            plates = sorted({int(m[1]) for n in names if (m := re.fullmatch(r"Metadata/plate_(\d+)\.(?:json|png|gcode)", n))}) or [1]
    except (zipfile.BadZipFile, json.JSONDecodeError):
        raise ValueError("That 3MF file is damaged.")
    if not mesh and not sliced: raise ValueError("There is no 3D model in that file.")
    used = {int(i) for i in re.findall(r'<filament id="(\d+)"', info)}
    fil = [{"type": t, "colour": c[:7], "used": not used or i + 1 in used}
           for i, (t, c) in enumerate(zip(s.get("filament_type", []), s.get("filament_colour", [])))]
    return {"kind": "project" if mesh else "sliced", "filaments": fil, "plates": plates if mesh else sliced,
            "printer": s.get("printer_model", "").replace("Bambu Lab ", ""), "nozzle": (s.get("nozzle_diameter") or ["0.4"])[0]}


def _child(cmd, folder, timeout):
    who = {"user": "nobody", "group": "nogroup", "extra_groups": []} if hasattr(os, "geteuid") and os.geteuid() == 0 else {}
    if who: subprocess.run(["chown", "-R", "nobody:nogroup", folder], check=True)
    env = {"PATH": os.environ.get("PATH", ""), "HOME": folder, "LC_ALL": "C.UTF-8", "LD_LIBRARY_PATH": os.path.join(ROOT, "bin")}
    try:
        return subprocess.run(["nice", "-n", "10", *cmd], cwd=folder, env=env, capture_output=True, text=True, errors="replace", timeout=timeout, **who)
    except subprocess.TimeoutExpired:
        raise ValueError("Slicing took too long. The model may be too detailed.")


def slice_file(src, info, dest, model, nozzle, spools, plate=1, quality=None, infill=None, supports=None, bed=PLATES[0], turn=False, scale=100):
    """spools: one {'idx','type','colour'} per filament in the file (one for a plain model). None keeps the file's own choice
    for quality, infill and supports. Writes dest (.gcode.3mf) and returns what it will take."""
    mach = machine(model, nozzle); M = profile("machine", mach); fits = fitting("process", mach)
    own, own_name = {}, None
    if info["kind"] == "project":
        with zipfile.ZipFile(src) as z: s = json.loads(z.read("Metadata/project_settings.config"))
        own_name = s.get("print_settings_id")
        changed = (s.get("different_settings_to_system") or [""])[0].split(";")
        own = {k: s[k] for k in changed if k in s and k not in ("compatible_printers", "print_settings_id")}
    name = quality or (own_name if own_name in fits else M["default_print_profile"])
    if name not in fits: raise ValueError("That quality does not fit this printer.")
    P = {**fits[name], **own}
    if infill is not None: P["sparse_infill_density"] = f"{infill}%"
    if supports is not None: P.update(enable_support=str(int(supports)), **({"support_type": "tree(auto)"} if supports else {}))
    if bed not in PLATES: raise ValueError("Unknown plate.")
    with tempfile.TemporaryDirectory() as t:
        part = os.path.join(t, "model" + os.path.splitext(src)[1].lower()); shutil.copyfile(src, part)
        if info["kind"] == "model" and not part.endswith(".stl"):
            r = _child([sys.executable, "-I", os.path.abspath(__file__), part, os.path.join(t, "converted.stl")], t, 240)
            part = os.path.join(t, "converted.stl")
            if r.returncode or not os.path.exists(part): raise ValueError("That model could not be read.")
        files = {"machine": M, "process": P, **{f"filament{i}": profile("filament", filament(mach, s["idx"], s["type"])) for i, s in enumerate(spools)}}
        for n, j in files.items():
            with open(os.path.join(t, n + ".json"), "w") as f: json.dump(j, f)
        out = os.path.join(t, "out.gcode.3mf")
        moved = info["kind"] == "model" or info["printer"] != model  # a designer's own layout is kept when the plate is the same
        r = _child([os.path.join(ROOT, "bin", "bambu-studio"), "--debug", "1", "--allow-newer-file", "--load-settings", "machine.json;process.json",
                    "--load-filaments", ";".join(f"filament{i}.json" for i in range(len(spools))),
                    "--filament-colour", ";".join(s["colour"] for s in spools), "--curr-bed-type", bed,
                    *(["--scale", str(scale / 100)] if scale != 100 else []), *(["--orient", "1"] if turn else []),
                    *(["--arrange", "1", "--ensure-on-bed"] if moved else []),
                    "--slice", str(plate if info["kind"] == "project" else 0), "--export-3mf", out, part], t, 900)
        if r.returncode or not os.path.exists(out):
            try:
                with open(os.path.join(t, "result.json")) as f: why = json.load(f)["error_string"]
            except (OSError, ValueError, KeyError): why = f"error {r.returncode}"
            if "fully inside" in why: raise ValueError("It does not fit on the plate. Make it smaller.")
            raise ValueError("The slicer refused it: " + why.split(" Please ")[0][:300])  # the rest is about Bambu Studio's window
        _tidy(out, dest, _index()["machine", f"Bambu Lab {model}"].get("model_id", ""))
    return result(dest)


def _tidy(src, dest, model_id):
    """Two gaps in the command line's output: it leaves out which printer the file is for, and after --orient it writes
    quotes inside quoted values, which breaks the XML."""
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dest + ".tmp", "w", zipfile.ZIP_DEFLATED) as b:
        for i in a.infolist():
            data = a.read(i)
            if i.filename == "Metadata/slice_info.config":
                data = data.replace(b'"printer_model_id" value=""', f'"printer_model_id" value="{model_id}"'.encode())
            if i.filename == "Metadata/model_settings.config":
                data = re.sub(rb'(value=")(.*)("/>)', lambda m: m[1] + m[2].replace(b'"', b"&quot;") + m[3], data)
            b.writestr(i.filename, data)
    os.replace(dest + ".tmp", dest)


def result(path, plate=None):
    with zipfile.ZipFile(path) as z:
        s = z.read("Metadata/slice_info.config").decode("utf-8", "ignore")
        plates = sorted(int(m[1]) for n in z.namelist() if (m := re.fullmatch(r"Metadata/plate_(\d+)\.gcode", n)))
        plate = plate or plates[0]; g = z.read(f"Metadata/plate_{plate}.gcode")
    part = next((p for p in s.split("<plate>") if f'"index" value="{plate}"' in p), s)
    num = lambda k: float((re.search(rf'"{k}" value="([\d.]+)"', part) or [0, 0])[1])
    return {"plate": plate, "minutes": round(num("prediction") / 60), "grams": round(num("weight"), 1),
            "used": sorted({int(i) - 1 for i in re.findall(r'<filament id="(\d+)"', part)}),
            "supports": b"\n; FEATURE: Support" in g, "layers": int((re.search(rb"; total layer number: (\d+)", g) or [0, 0])[1])}


def picture(path, plate, dest, size=(960, 720)):
    """Draws the sliced layers, so what you see is what will be printed: supports and orientation included."""
    import cv2
    import numpy as np
    from vision import GcodeModel
    g = GcodeModel.load(path, plate)
    if not g.layers: raise ValueError("The sliced file has no layers.")
    def flat(x, y, z): return np.stack([(x - y) * .7071, (x + y) * .4082 + z * .8165], -1)  # looking down from the front corner
    segs = [(z, flat(s[:, 0], s[:, 1], z), flat(s[:, 2], s[:, 3], z)) for z, s in g.layers]
    body = segs[1:] or segs  # layer 1 also holds the purge line at the edge of the plate
    pts = np.concatenate([p for _, a, b in body for p in (a, b)]); lo, hi = np.percentile(pts, .05, 0), np.percentile(pts, 99.95, 0)
    k = min((size[0] - 80) / max(hi[0] - lo[0], 1), (size[1] - 80) / max(hi[1] - lo[1], 1)); mid = (lo + hi) / 2
    put = lambda p: np.round(((p - mid) * k * [1, -1] + [size[0] / 2, size[1] / 2]) * 16).astype(np.int32)
    img = np.full((size[1], size[0], 3), (18, 9, 5), np.uint8); top = segs[-1][0]
    width = max(1, round(.42 * k))
    for z, a, b in segs:
        t = z / top; d = b - a; way = d[:, 0] * d[:, 1] / np.maximum((d ** 2).sum(1), 1e-6)  # which way a line runs on the picture
        lines = np.stack([put(a), put(b)], 1)
        for m, lit in ((way < -.2, .62), (abs(way) <= .2, 1), (way > .2, .85)):  # one shade per direction reads as light on the walls
            if m.any(): cv2.polylines(img, list(lines[m]), False, tuple(c * (.55 + .45 * t) * lit for c in (255, 178, 110)), width, cv2.LINE_AA, 4)
    cv2.imwrite(dest, img, [cv2.IMWRITE_JPEG_QUALITY, 88])


if __name__ == "__main__":  # the converting child: STEP, OBJ or plain 3MF to STL
    import trimesh
    src, out = sys.argv[1:]
    mesh = trimesh.load(src, force="mesh")
    if src.endswith((".step", ".stp")): mesh.apply_scale(1000)  # the STEP reader answers in metres
    if not len(mesh.faces): sys.exit(1)
    mesh.export(out)
