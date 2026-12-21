"""Train the Spoolwatch failure classifier (MobileNetV3-small) and export ONNX.

  python train.py DATASET_DIR --out ../spoolwatch/model   [--epochs 8] [--init model.pt]

DATASET_DIR/{train,val,test_*}/{ok,spaghetti,...}/*.jpg  (from build_dataset.py, or your own frames).
Fine-tune on your printer: put your frames in the same layout and pass --init with the shipped model.pt.
Writes model.onnx, labels.json, model.pt, metrics.json. The ONNX is checked against cv2.dnn (what the add-on runs).
"""
import argparse, glob, json, os, sys, time
import numpy as np
import torch, torchvision
from torch import nn
from torchvision import transforms as T

MEAN, STD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]  # must match vision.Classifier


class Remap:  # picklable (Windows DataLoader workers): split class index -> training class index
    def __init__(self, src, dst): self.m = [dst.index(c) for c in src]
    def __call__(self, t): return self.m[t]


def loaders(root, classes):
    tf_train = T.Compose([T.RandomResizedCrop(224, scale=(0.5, 1), ratio=(0.6, 1.8)), T.RandomHorizontalFlip(),
                          T.ColorJitter(0.4, 0.4, 0.4, 0.15), T.RandomGrayscale(0.2), T.ToTensor(), T.Normalize(MEAN, STD)])
    tf_eval = T.Compose([T.Resize((224, 224)), T.ToTensor(), T.Normalize(MEAN, STD)])
    tr = torchvision.datasets.ImageFolder(os.path.join(root, "train"), tf_train)
    assert tr.classes == classes, (tr.classes, classes)
    counts = np.bincount(tr.targets, minlength=len(classes))
    w = (1.0 / counts)[tr.targets]  # balanced sampling: sources and classes are very uneven
    sampler = torch.utils.data.WeightedRandomSampler(torch.tensor(w, dtype=torch.double), len(tr), replacement=True)
    evals = {}
    for d in sorted(glob.glob(os.path.join(root, "*"))):
        name = os.path.basename(d)
        if name != "train" and os.path.isdir(d):
            ds = torchvision.datasets.ImageFolder(d, tf_eval)
            # map this split's class indices onto the training classes (a test split may lack a class)
            ds.target_transform = Remap(ds.classes, classes)
            evals[name] = ds
    return torch.utils.data.DataLoader(tr, 48, sampler=sampler, num_workers=4, persistent_workers=True), evals, counts


@torch.no_grad()
def probs(net, ds):
    net.eval(); P, Y = [], []
    for x, y in torch.utils.data.DataLoader(ds, 96, num_workers=4):
        P.append(torch.softmax(net(x), 1)); Y.append(y)
    return torch.cat(P).numpy(), torch.cat(Y).numpy()


def report(P, Y, classes, th):
    ok = classes.index("ok")
    fail = 1 - P[:, ok]
    pred_fail, is_fail = fail >= th, Y != ok
    r = {"n": int(len(Y)), "accuracy": float(((pred_fail) == is_fail).mean())}
    if is_fail.any(): r["failure_recall"] = float(pred_fail[is_fail].mean())
    if (~is_fail).any(): r["false_alarm_rate"] = float(pred_fail[~is_fail].mean())
    return r


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("data"); ap.add_argument("--out", required=True)
    ap.add_argument("--epochs", type=int, default=8); ap.add_argument("--init"); a = ap.parse_args()
    classes = sorted(os.listdir(os.path.join(a.data, "train")))
    assert "ok" in classes, "need an 'ok' class"
    train, evals, counts = loaders(a.data, classes)
    print("classes", classes, "train counts", counts.tolist(), "eval splits", {k: len(v) for k, v in evals.items()})
    net = torchvision.models.mobilenet_v3_small(weights="DEFAULT")
    net.classifier[-1] = nn.Linear(net.classifier[-1].in_features, len(classes))
    if a.init: net.load_state_dict(torch.load(a.init))
    opt = torch.optim.AdamW(net.parameters(), 5e-4, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 1e-3, total_steps=a.epochs * len(train))
    best, best_state = -1, None
    for ep in range(a.epochs):
        net.train(); t0 = time.time(); loss_sum = 0
        for x, y in train:
            opt.zero_grad(); loss = nn.functional.cross_entropy(net(x), y, label_smoothing=0.05)
            loss.backward(); opt.step(); sched.step(); loss_sum += loss.item()
        P, Y = probs(net, evals["val"])
        r = report(P, Y, classes, 0.5)
        print(f"epoch {ep + 1}/{a.epochs} loss {loss_sum / len(train):.3f} val {r} ({time.time() - t0:.0f}s)", flush=True)
        score = r["accuracy"]
        if score > best: best, best_state = score, {k: v.clone() for k, v in net.state_dict().items()}
    net.load_state_dict(best_state)
    # threshold: lowest that keeps val false alarms <= 2% (a false pause is costly)
    P, Y = probs(net, evals["val"]); ok = classes.index("ok")
    fail_ok = np.sort(1 - P[Y == ok, ok])
    th = float(max(0.5, fail_ok[int(len(fail_ok) * 0.98)] + 1e-3)) if len(fail_ok) else 0.5
    metrics = {"classes": classes, "threshold": th, "train_counts": counts.tolist(),
               "splits": {k: report(*probs(net, ds), classes, th) for k, ds in evals.items()}}
    print(json.dumps(metrics, indent=1))
    os.makedirs(a.out, exist_ok=True)
    torch.save(net.state_dict(), os.path.join(a.out, "model.pt"))
    onnx = os.path.join(a.out, "model.onnx")
    torch.onnx.export(net.eval(), torch.zeros(1, 3, 224, 224), onnx, opset_version=13, dynamo=False,
                      input_names=["in"], output_names=["logits"])
    json.dump(classes, open(os.path.join(a.out, "labels.json"), "w"))
    json.dump(metrics, open(os.path.join(a.out, "metrics.json"), "w"), indent=1)
    # parity: the add-on runs cv2.dnn on BGR frames, torch saw RGB tensors; outputs must agree
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "spoolwatch"))
    import cv2
    from vision import Classifier
    clf = Classifier(onnx, os.path.join(a.out, "labels.json"), th)
    img_path = evals["val"].samples[0][0]
    bgr = cv2.imread(img_path)
    with torch.no_grad():
        t = T.Compose([T.ToTensor(), T.Normalize(MEAN, STD)])(cv2.cvtColor(cv2.resize(bgr, (224, 224)), cv2.COLOR_BGR2RGB)).unsqueeze(0)
        p_torch = torch.softmax(net(t), 1)[0].numpy()
    label, p_cv, _ = clf(bgr)
    assert label == classes[int(p_torch.argmax())] and abs(p_cv - p_torch.max()) < 0.02, (label, p_cv, p_torch)
    print("ONNX/cv2.dnn parity OK; wrote", a.out)


if __name__ == "__main__":
    main()
