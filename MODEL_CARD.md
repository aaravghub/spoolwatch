# Spoolwatch classifier: model card

**What it is.** A MobileNetV3-small image classifier with two classes, `ok` and `spaghetti`. It is exported to ONNX (`spoolwatch/model/model.onnx`) and runs on the CPU through OpenCV's `cv2.dnn`. A frame scores as a failure at a spaghetti probability of 0.739 or more (`labels.json`, `metrics.json`).

**What it is for.** A second opinion beside the G-code geometry check on CoreXY printers. There it warns by default and does not pause. On the A1 and A1 mini it is the only check.

## Training data (openly licensed only)

| Source | Licence | Used for |
|---|---|---|
| [SKZ Errors in Additive Manufacturing, plate camera](https://huggingface.co/datasets/DasKunststoffZentrumSKZ/Errors_Additive_Manufacturing_Plattform_Cam) | CC BY-SA 4.0 | real spaghetti and good prints (another printer) |
| [v2thegreat/bambu-timelapse-dataset](https://huggingface.co/datasets/v2thegreat/bambu-timelapse-dataset) | CC BY 4.0 | good Bambu chamber frames; SKZ spaghetti pasted into some (25% of pastes darkened to cover black filament) |
| [lekangji/Print-Failure-Detection](https://github.com/lekangji/Print-Failure-Detection) | MIT | webcam photos of failures and good prints |

Twelve Bambu timelapse clips were left out after review (air prints and unclear clips). Datasets with no licence, a non-commercial licence or AGPL were not used.

Because the training data includes CC BY-SA images, the weights are released under **CC BY-SA 4.0**. The code is MIT.

## Results on held-out data (threshold 0.739)

| Test set | Frames | Failures caught | False alarms |
|---|---|---|---|
| SKZ plate camera, real failures | 312 | 99.4% | 0% |
| Webcam photos (lekangji) | 73 | 94.6% | 5.9% |
| Bambu chamber frames with real spaghetti pasted in | 282 | 79.6% | 1.1% |
| Real Bambu prints, all good | 41 | not tested | 2.4% (1 frame) |
| Validation split | 490 | 93.3% | 1.6% |

## Known limits

- **No real Bambu failure footage was available.** Failure detection on Bambu cameras is measured only with pasted spaghetti.
- **Hard negative.** On a good print with dark, draped organic shapes, 9 of 48 frames scored above the threshold, up to 5 in a row. That is why the classifier does not pause CoreXY printers by default. It also means a classifier-only setup (A1) can pause a good print like this one: keep dry-run on until you have watched a few of your own prints.
- **Tall organic prints.** Scored after release on the landing page's field of frames: one late frame of a tall white print with tree supports scored 0.95. That frame comes from the held-out timelapse, but from after the 5–70% span the test set sampled. On that page 3 of 29 good frames score above the threshold.
- It sees only spaghetti. Nozzle clumps and layer shifts are not in its classes.
- Frames are about 720p at 0.5–1 fps. Small failures are missed.

## Fine-tuning on your printer

Collect your own frames into `train/` and `val/` folders by class, then run `python training/train.py DATA --out model --init spoolwatch/model/model.pt`. Put the resulting `model.onnx` and `labels.json` in `/share/spoolwatch/` (add-on) or pass `--model` and `--labels`.
