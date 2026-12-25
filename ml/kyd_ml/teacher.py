"""
DINOv2 "teacher" for knowledge distillation (D-035). Runs on the Colab GPU with PyTorch + transformers
(both preinstalled on Colab).

    python -m kyd_ml.train --prepare-only --clean      # first: classes + image list → export/classes.json
    python -m kyd_ml.teacher [--model facebook/dinov2-large]
    python -m kyd_ml.train --teacher ...               # then: the phone model learns from the teacher

1. Embeds every image listed in classes.json with DINOv2 (square center crop like the app, plus a mirrored copy,
   averaged). Saved in chunks to export/teacher/, so a Colab disconnect only loses the chunk in progress; re-run
   to continue.
2. Trains a linear classifier on the train-split embeddings (class-balanced), keeping the epoch with the best
   val accuracy. Large self-supervised models separate look-alike breeds well even from few photos.
3. Writes export/teacher_probs.npz (paths, classes, probabilities) for `kyd_ml.train --teacher`, and
   export/teacher_report.md (teacher accuracy: all, well-covered and limited breeds).

Model: DINOv2 by Meta AI (US), Apache-2.0 code and weights; dataset/model origin policy D-008 allows it.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ML = Path(__file__).resolve().parents[1]
DATA = ML / "data"
EXPORT = ML / "export"
CLASSES_JSON = EXPORT / "classes.json"
TEACHER_NPZ = EXPORT / "teacher_probs.npz"
CHUNKS = EXPORT / "teacher"
LIMITED_BELOW = 60  # same as kyd_ml.train (not imported: that module loads TensorFlow)
MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)


def chunk_ranges(n: int, size: int) -> list[tuple[int, int]]:
    return [(i, min(i + size, n)) for i in range(0, n, size)]


def class_weights(train_labels: list[int], n_classes: int) -> np.ndarray:
    """1/sqrt(count), mean 1 over the classes present: rare breeds count more, without swamping the common ones."""
    counts = Counter(train_labels)
    w = np.array([1 / math.sqrt(counts[c]) if counts.get(c) else 0.0 for c in range(n_classes)], dtype=np.float32)
    return w / w[w > 0].mean()


def group_accuracy(pred: np.ndarray, y: np.ndarray, classes: list[str], limited: set[str]) -> dict[str, tuple[float, int]]:
    out = {}
    lim = np.array([classes[i] in limited for i in y], dtype=bool)
    for name, mask in (("all", np.ones_like(lim)), ("well-covered", ~lim), ("limited", lim)):
        if mask.any():
            out[name] = (float((pred[mask] == y[mask]).mean()), int(mask.sum()))
    return out


def embed(paths: list[str], model_name: str, batch: int, chunk: int) -> np.ndarray:
    import torch
    from PIL import Image
    from transformers import AutoModel

    device = "cuda" if torch.cuda.is_available() else "cpu"
    CHUNKS.mkdir(parents=True, exist_ok=True)
    tag = model_name.replace("/", "_")
    model = None
    mean = torch.tensor(MEAN).view(1, 3, 1, 1)
    std = torch.tensor(STD).view(1, 3, 1, 1)

    def load(p: str) -> np.ndarray:
        img = Image.open(DATA / p).convert("RGB")
        w, h = img.size
        s = min(w, h)
        img = img.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s)).resize((224, 224), Image.BICUBIC)
        return np.asarray(img, dtype=np.uint8)

    out = []
    for k, (a, b) in enumerate(chunk_ranges(len(paths), chunk)):
        f = CHUNKS / f"{tag}_{k:04d}.npz"
        if f.exists():
            z = np.load(f, allow_pickle=False)
            if list(z["paths"]) == paths[a:b]:
                out.append(z["feats"])
                continue
        if model is None:
            model = AutoModel.from_pretrained(model_name).to(device).eval()
        feats = []
        for i in range(a, b, batch):
            x = torch.from_numpy(np.stack([load(p) for p in paths[i:min(i + batch, b)]])).permute(0, 3, 1, 2).float() / 255
            x = ((x - mean) / std).to(device)
            with torch.no_grad(), torch.autocast(device, enabled=device == "cuda"):
                both = []
                for view in (x, torch.flip(x, dims=[3])):  # the photo and its mirror image
                    h = model(pixel_values=view).last_hidden_state
                    both.append(torch.cat([h[:, 0], h[:, 1:].mean(1)], dim=1).float())  # CLS + mean patch token
                feats.append(((both[0] + both[1]) / 2).cpu().numpy().astype(np.float16))
        feats = np.concatenate(feats)
        np.savez(f, paths=np.array(paths[a:b]), feats=feats)
        print(f"  embedded {b}/{len(paths)} images", flush=True)
        out.append(feats)
    return np.concatenate(out)


def train_head(x: np.ndarray, y: np.ndarray, split: np.ndarray, n_classes: int, epochs: int) -> np.ndarray:
    """Linear classifier on standardized embeddings; returns probabilities for every row (best val epoch)."""
    import torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    xt = torch.from_numpy(x.astype(np.float32))
    tr = split == "train"
    mu, sd = xt[tr].mean(0), xt[tr].std(0) + 1e-6
    xt = ((xt - mu) / sd).to(device)
    yt = torch.from_numpy(y).long().to(device)
    w = torch.from_numpy(class_weights(list(y[tr]), n_classes)).to(device)
    head = torch.nn.Linear(x.shape[1], n_classes).to(device)
    opt = torch.optim.AdamW(head.parameters(), lr=1e-3, weight_decay=1e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs)
    loss_fn = torch.nn.CrossEntropyLoss(weight=w, label_smoothing=0.1)
    tri = torch.nonzero(torch.from_numpy(tr)).squeeze(1).to(device)
    va = torch.from_numpy(split == "val").to(device)
    best, best_state = -1.0, None
    for ep in range(epochs):
        head.train()
        for idx in tri[torch.randperm(len(tri), device=device)].split(1024):
            opt.zero_grad()
            loss_fn(head(xt[idx]), yt[idx]).backward()
            opt.step()
        sched.step()
        head.eval()
        with torch.no_grad():
            acc = (head(xt[va]).argmax(1) == yt[va]).float().mean().item() if va.any() else 0.0
        if acc > best:
            best, best_state = acc, {k: v.clone() for k, v in head.state_dict().items()}
        if (ep + 1) % 10 == 0:
            print(f"  head epoch {ep + 1}/{epochs}: val accuracy {acc:.3f} (best {best:.3f})", flush=True)
    head.load_state_dict(best_state)
    with torch.no_grad():
        return torch.softmax(head(xt), dim=1).cpu().numpy()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="facebook/dinov2-large", help="Hugging Face id (dinov2-base is faster)")
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--chunk", type=int, default=2048, help="images per saved chunk")
    ap.add_argument("--epochs", type=int, default=100, help="linear-head epochs (fast: features are precomputed)")
    args = ap.parse_args()

    if not CLASSES_JSON.exists():
        raise SystemExit(f"{CLASSES_JSON} missing: run `python -m kyd_ml.train --prepare-only --clean` first")
    meta = json.loads(CLASSES_JSON.read_text())
    classes, keep = meta["classes"], set(meta["paths"])
    index = {c: i for i, c in enumerate(classes)}
    df = pd.read_csv(DATA / "manifest.csv")
    df = df[df["path"].isin(keep) & df["breed_id"].isin(index)].sort_values("path").reset_index(drop=True)
    print(f"teacher: {len(classes)} classes, {len(df)} images, model {args.model}")

    x = embed(list(df["path"]), args.model, args.batch, args.chunk)
    y = np.array([index[b] for b in df["breed_id"]])
    split = df["split"].to_numpy()
    probs = train_head(x, y, split, len(classes), args.epochs)

    np.savez(TEACHER_NPZ, paths=df["path"].to_numpy().astype(str), classes=np.array(classes), probs=probs.astype(np.float16))
    train_counts = Counter(df[df.split == "train"]["breed_id"])
    limited = {c for c in classes if train_counts.get(c, 0) < LIMITED_BELOW}
    test = split == "test"
    groups = group_accuracy(probs[test].argmax(1), y[test], classes, limited)
    lines = ["# Teacher (DINOv2 linear) accuracy, held-out test split", "", f"- model: {args.model} · classes: {len(classes)}"]
    lines += [f"- {k}: **{acc:.3f}** on {n} test images" for k, (acc, n) in groups.items()]
    (EXPORT / "teacher_report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"wrote {TEACHER_NPZ}; next: python -m kyd_ml.train --teacher ...")


if __name__ == "__main__":
    main()
