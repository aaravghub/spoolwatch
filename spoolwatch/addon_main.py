"""Add-on entrypoint: /data/options.json -> monitor.py args. Files live in /share/spoolwatch/."""
import json, os
import monitor

o = json.load(open("/data/options.json"))
share = "/share/spoolwatch"
os.makedirs(share, exist_ok=True)
p = o["printer_prefix"]
argv = ["--source", "ha", "--calib", f"{share}/calib.json", "--evidence", f"{share}/evidence",
        "--camera", f"camera.{p}_camera", "--layer-entity", f"sensor.{p}_current_layer",
        "--task-entity", f"sensor.{p}_task_name", "--status-entity", f"sensor.{p}_print_status",
        "--pause-entity", f"button.{p}_pause_printing",
        "--diff-thresh", str(o["diff_thresh"]), "--max-blob-px", str(o["max_blob_px"]),
        "--min-coverage", str(o["min_coverage"]), "--min-layer", str(o["min_layer"]), "--strikes", str(o["strikes"])]
if o.get("printer_ip") and o.get("access_code"):
    argv += ["--ip", o["printer_ip"], "--code", o["access_code"]]
if os.path.exists(f"{share}/model.onnx"):  # your own fine-tuned model wins over the bundled one
    argv += ["--model", f"{share}/model.onnx", "--labels", f"{share}/labels.json"]
if o.get("printer_type") == "bedslinger":
    argv.append("--classifier-only")
if o.get("classifier_pauses"):
    argv.append("--classifier-pauses")
if o["dry_run"]:
    argv.append("--dry-run")
if o.get("printer_type") != "bedslinger" and not os.path.exists(f"{share}/calib.json"):
    raise SystemExit(f"missing {share}/calib.json - run calibrate.py once and copy it there")
a = monitor.parse(argv)
monitor.run(a, monitor.HASource(a.ha_url, a.ha_token, a.camera, a.layer_entity, a.task_entity, a.status_entity, a.pause_entity))
