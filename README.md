# Spoolwatch

Open-source print failure detection for Bambu Lab printers (P1S/P1P, X1, P2S, H2D, A1 and A1 mini).
It watches the printer's own chamber camera, checks each layer against the job's G-code, and pauses the print when it drifts.
No extra camera and no extra computer at the printer.

Website and docs: https://spoolwatch.aaravgupta.me

Three ways to run it:
- **Home Assistant add-on**, next to the [ha-bambulab](https://github.com/greghesp/ha-bambulab) integration.
- **Docker with the dashboard** on any always-on Linux machine on your network: `SPOOLWATCH_HOST=<that machine's address> docker compose up -d`, then open `http://<address>:8778` and type each printer's access code. It finds the printers and starts with every print. From a phone or computer you can watch the cameras, look through past prints and failures, set the sensitivity, calibrate, pause or stop, and slice and print STL, STEP, OBJ and 3MF files or a MakerWorld link. **It has no login:** anyone who can open it can start a print, so use a home network or Tailscale address, never a public one. The image includes Bambu Studio for slicing (x86-64 only, about 2.3 GB on disk).
- **Python** straight from `spoolwatch/`: `python monitor.py --source direct --ip ... --code ... --serial ... --calib calib.json --dry-run`.

Full docs: `site/docs.html`. Landing page: the React app in `web/`. `cd web && npm run build` builds it into `dist/`, along with the shared images, fonts, docs page and 404 page from `site/`; `npx wrangler deploy` publishes `dist/`.

## Why it doesn't run on the printer
- The P1 and X1 series have no open way to run code on the printer: the firmware is signed.
- Home Assistant, Docker or Python run on a box you already have (Pi, NUC, NAS).

## Two checks
- **Geometry (CoreXY printers).** Compares each frame with the empty bed and the projected G-code footprint. This is the check that pauses.
- **Classifier (all printers).** A MobileNetV3-small ONNX model scores each frame for spaghetti. On CoreXY printers it only warns unless `classifier_pauses` / `--classifier-pauses` is on. On the A1 and A1 mini (`printer_type: bedslinger` / `--classifier-only`) it is the only check, and it pauses. See [MODEL_CARD.md](MODEL_CARD.md).

## How it detects failures
1. **Reference.** During the prepare phase (layer 0), the toolhead sweeps the bed for auto-leveling. A median of those frames gives a clean empty-bed image. If the prepare phase is too short, layer 1 is used instead.
2. **Expected footprint.** Each frame is matched to the current layer from HA. Every extrusion move printed so far is projected into the camera image. The calibration accounts for the bed dropping by Z.
3. **Changes.** The reference is warped to the current bed height and subtracted from the frame. The pixel-wise minimum over the last 4 frames is kept, which removes the moving toolhead. The volume the gantry sweeps is masked out.
4. **Spaghetti or blob.** A persistent changed blob outside the footprint, larger than `max_blob_px`.
5. **Detached part or air printing.** Too little of the expected new layers is visible (`min_coverage`).
6. **Classifier.** The bundled ONNX model (`spoolwatch/model/`) scores spaghetti. Your own model in `/share/spoolwatch/model.onnx` replaces it.
7. **Pause.** After `strikes` bad frames in a row, it presses the pause button through HA. It also sends an HA notification and saves an evidence image plus masks to `/share/spoolwatch/evidence/`.

## Setup
1. **Printer.**
   - Turn on LAN Only mode and Developer Mode (Settings > WLAN).
   - Turn on LAN liveview.
   - Firmware 01.08.02 and later blocks third-party pause commands unless Developer Mode is on.
   - Developer Mode turns off cloud and Bambu Handy features.
2. **HA integration.** Install [ha-bambulab](https://github.com/greghesp/ha-bambulab) (HACS).
   - In Developer Tools > States, find your printer's entities.
   - The add-on expects `camera.<prefix>_camera`, `sensor.<prefix>_current_layer`, `sensor.<prefix>_task_name`, `sensor.<prefix>_print_status` and `button.<prefix>_pause_printing`.
   - Set `printer_prefix` to match. These entity names are a best guess and were not checked against a live install.
3. **Calibrate once, on a PC with a screen.** (With the Docker dashboard, use Settings > Calibrate on the page instead.)
   - Run `pip install opencv-python numpy paho-mqtt`. The headless OpenCV build has no click window.
   - Steps, from `spoolwatch/`:
     ```
     python calibrate.py snap --ip PRINTER_IP --code ACCESS_CODE --prefix chess_ --n 20    # hold a printed 9x6 chessboard in the chamber, move it between frames
     python calibrate.py lens shots/chess_*.jpg --cols 9 --rows 6                           # recommended: the lens is 110-119 deg
     python calibrate.py snap --ip PRINTER_IP --code ACCESS_CODE --prefix z0_               # empty plate, bed at Z=0 (after homing)
     python calibrate.py snap --ip PRINTER_IP --code ACCESS_CODE --prefix z150_             # bed lowered to Z=150 (Studio > Device > Z jog)
     python calibrate.py bed shots/z0_00.jpg:0 shots/z150_00.jpg:150                        # click 4 plate corners in each
     python calibrate.py check shots/z0_00.jpg:0                                            # green grid must sit on the plate
     ```
   - Copy `calib.json` to `/share/spoolwatch/calib.json` on HA.
   - Redo `bed` if the camera or plate moves.
4. **Install the add-on.**
   - Add this repository under Settings > Add-ons > Add-on store > Repositories, or copy this folder to `/addons/spoolwatch/` on HA, using the Samba or SSH add-on.
   - Go to Settings > Add-ons > Add-on store, open the menu and choose "Check for updates". Install **Spoolwatch**.
   - Set `printer_ip` and `access_code`. The add-on uses them to fetch the job's `.gcode.3mf` over FTPS.
5. **Tune with `dry_run: true` first.**
   - Watch the add-on log for `blob=` and `coverage=` on good prints.
   - Set `max_blob_px` a good margin above the largest good-print value, then set `dry_run: false`.
6. **Optional: your own model.**
   - Collect your own frames into `data/train/ok`, `data/train/spaghetti`, `data/val/ok` and `data/val/spaghetti`.
   - Run `python training/train.py data --out model --init spoolwatch/model/model.pt` (needs PyTorch and torchvision).
   - Copy `model.onnx` and `labels.json` to `/share/spoolwatch/`.

## Tests
`python spoolwatch/selftest.py` renders a synthetic P1S camera with a moving toolhead, a moving gantry and a dropping bed. It checks:
- the G-code parser
- calibration from 8 clicked points with 1 px click noise
- a good print with no false alarm
- spaghetti caught
- a detached part caught
- the full monitor loop with a fake printer

`python spoolwatch/test_dashboard.py` drives the dashboard over HTTP with a fake printer: setup, a print, a failure, a pause, settings, calibration, upload, slicing, sending a print and a restart. It slices for real where Bambu Studio is installed (the dashboard image) and fakes the slicer elsewhere. `python spoolwatch/test_calibration.py` checks the folded-paper calibration against a simulated wide-angle camera.

## Limits
- Fails until checked on your printer:
  - the HA entity names
  - the job file's folder on the SD card (it tries `/`, `/cache`, `/model`)
- Camera is about 720p at 0.5–1 fps. It catches large failures (spaghetti, detachment, big blobs), not single-layer defects.
- Material hidden behind the toolhead or gantry is not seen.
- Filament close to the plate's colour lowers the detached-part signal. Lower `diff_thresh` or rely on the ML classifier.
- Only one camera client is assumed on the P1. The add-on reads frames through HA's camera proxy, so it does not open a second stream.

- Nobody has run this on a real printer or a live Home Assistant yet. Everything above was tested on a rendered printer (`selftest.py`) and on public images.

## Licence
Code: MIT. Model weights: CC BY-SA 4.0 (trained on CC BY-SA data). Not affiliated with Bambu Lab.
