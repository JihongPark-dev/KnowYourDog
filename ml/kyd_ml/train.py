"""
Fine-tune a breed classifier on data/manifest.csv and export it for the app.

    python -m kyd_ml.train --prepare-only --clean       # pick classes (+ dog gate) → export/classes.json
    python -m kyd_ml.teacher                             # optional, PyTorch: DINOv2 teacher → export/teacher_probs.npz
    python -m kyd_ml.train [--backbone s] [--img 300] [--teacher] [--clean] [--resume] [--mixed-precision]
    python -m kyd_ml.train --export-only        # eval + TFLite from the best checkpoint so far

Colab disconnects (GPU limit) are expected: progress is saved after every epoch to export/ (on Drive in the
notebook). Re-run with --resume to continue where it stopped, or --export-only to ship the best model so far.

Designed for a free Colab GPU (see ml/train_colab.ipynb). Requires: tensorflow>=2.16, pandas.

Pipeline
  1. (--clean) drop photos that an ImageNet model doesn't think contain a dog (drawings, people, logos)
  2. classes = breeds with >= --min-per-breed training images (taxonomy.json "trainable")
  3. class-balanced training: per-class cap + inverse-sqrt class weights, so Labradors don't dominate
  4. EfficientNetV2-S (default; -B0 with --backbone b0), ImageNet weights, head-only warm-up, then full fine-tune.
     With --teacher (D-035), training targets mix the true label with a large DINOv2 model's predictions
     (knowledge distillation): the small phone model learns which breeds look alike, which helps rare breeds most.
  5. evaluate on the held-out test split: top-1/top-3, per-class accuracy, most-confused pairs
  6. export TFLite (float16 weights, float32 input 0..255) + labels JSON -> ml/export/

Checkpoints (export/): last.weights.h5 (every epoch), best.weights.h5 (best val accuracy, either phase),
train_state.json (classes, settings, epochs done per phase, best score). The final model is always the best one.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import tensorflow as tf
from tensorflow import keras

ML = Path(__file__).resolve().parents[1]
DATA = ML / "data"
EXPORT = ML / "export"
IMAGENET_DOG = range(151, 269)  # 1000-class ImageNet indices of dog breeds
MIN_PER_BREED = 15  # D-035: every breed with at least this many training photos is a class
LIMITED_BELOW = 60  # classes with fewer training photos are marked "limited" (app needs more confidence)
BACKBONES = {"b0": ("EfficientNetV2B0", 260, 48), "s": ("EfficientNetV2S", 300, 32)}  # model, default img, batch
CLASSES_JSON = EXPORT / "classes.json"  # written by --prepare-only, read by kyd_ml.teacher
TEACHER_NPZ = EXPORT / "teacher_probs.npz"  # written by kyd_ml.teacher
KD_ALPHA, KD_T = 0.5, 2.0  # target = ALPHA * one-hot + (1 - ALPHA) * teacher probs softened by temperature T


def load_image(path: tf.Tensor, size: int) -> tf.Tensor:
    """Center-crop to square, then resize: matches the app, where the picker crops to a square."""
    img = tf.io.decode_image(tf.io.read_file(path), channels=3, expand_animations=False)
    h, w = tf.shape(img)[0], tf.shape(img)[1]
    side = tf.minimum(h, w)
    img = tf.image.crop_to_bounding_box(img, (h - side) // 2, (w - side) // 2, side, side)
    img = tf.image.resize(tf.cast(img, tf.float32), (size, size), antialias=True)
    return img  # 0..255, the model has its own preprocessing layer


def dog_gate(paths: list[str], batch: int = 64) -> np.ndarray:
    """Probability mass on ImageNet dog classes for each image (0..1)."""
    gate = keras.applications.EfficientNetV2B0(weights="imagenet", include_preprocessing=True)
    ds = tf.data.Dataset.from_tensor_slices(paths).map(lambda p: load_image(p, 224), num_parallel_calls=tf.data.AUTOTUNE)
    probs = gate.predict(ds.batch(batch).prefetch(2), verbose=1)
    return probs[:, list(IMAGENET_DOG)].sum(axis=1)


def make_ds(df: pd.DataFrame, class_index: dict[str, int], size: int, batch: int, train: bool,
            soft: np.ndarray | None = None) -> tf.data.Dataset:
    """(image, target) batches. Targets are one-hot, or the given soft targets (rows aligned with df)."""
    paths = [str(DATA / p) for p in df["path"]]
    if soft is None:
        soft = np.eye(len(class_index), dtype=np.float32)[[class_index[b] for b in df["breed_id"]]]
    ds = tf.data.Dataset.from_tensor_slices((paths, soft.astype(np.float32)))
    if train:
        ds = ds.shuffle(len(paths), reshuffle_each_iteration=True)
    ds = ds.map(lambda p, y: (load_image(p, size), y), num_parallel_calls=tf.data.AUTOTUNE).batch(batch)
    if train:
        # Augment in the input pipeline (not in the model) so the exported TFLite model stays clean.
        aug = keras.Sequential(
            [
                keras.layers.RandomFlip("horizontal"),
                keras.layers.RandomRotation(0.06),
                keras.layers.RandomZoom((-0.35, 0.1)),
                keras.layers.RandomTranslation(0.08, 0.08),
                keras.layers.RandomContrast(0.15),
                keras.layers.RandomBrightness(0.15, value_range=(0, 255)),
            ],
            name="augment",
        )
        ds = ds.map(lambda x, y: (tf.clip_by_value(aug(x, training=True), 0, 255), y), num_parallel_calls=tf.data.AUTOTUNE)
    return ds.prefetch(tf.data.AUTOTUNE)


def teacher_targets(df: pd.DataFrame, classes: list[str]) -> np.ndarray:
    """Distillation targets for df's rows: ALPHA * one-hot + (1 - ALPHA) * teacher probs at temperature T.
    Rows the teacher didn't score (shouldn't happen) fall back to one-hot."""
    t = np.load(TEACHER_NPZ, allow_pickle=False)
    if list(t["classes"]) != classes:
        raise SystemExit(f"{TEACHER_NPZ.name} was made for different classes: re-run kyd_ml.teacher")
    row = {p: i for i, p in enumerate(t["paths"])}
    probs = t["probs"].astype(np.float32)
    soft = probs ** (1.0 / KD_T)
    soft /= soft.sum(axis=1, keepdims=True)
    index = {c: i for i, c in enumerate(classes)}
    onehot = np.eye(len(classes), dtype=np.float32)[[index[b] for b in df["breed_id"]]]
    out = onehot.copy()
    missing = 0
    for k, p in enumerate(df["path"]):
        i = row.get(p)
        if i is None:
            missing += 1
        else:
            out[k] = KD_ALPHA * onehot[k] + (1 - KD_ALPHA) * soft[i]
    if missing:
        print(f"note: {missing} training images have no teacher score; using their plain labels")
    return out


def build_model(n_classes: int, size: int, backbone: str = "s") -> tuple[keras.Model, keras.Model]:
    base = getattr(keras.applications, BACKBONES[backbone][0])(
        include_top=False, weights="imagenet", include_preprocessing=True, input_shape=(size, size, 3)
    )
    inp = keras.Input((size, size, 3))
    x = base(inp, training=False)
    x = keras.layers.GlobalAveragePooling2D()(x)
    x = keras.layers.Dropout(0.3)(x)
    out = keras.layers.Dense(n_classes, activation="softmax", dtype="float32")(x)
    return keras.Model(inp, out), base


STATE = EXPORT / "train_state.json"
LAST = EXPORT / "last.weights.h5"
BEST = EXPORT / "best.weights.h5"


OLD_BEST = EXPORT / "best.keras"  # written by the pre-resume script (best fine-tune epoch only)


def import_old_checkpoint(model: keras.Model, state: dict, n_classes: int) -> None:
    """Start from an old-script best.keras (saved during fine-tuning) so earlier GPU hours aren't lost.

    The old script had no state file: we assume the head phase finished (best.keras was only written while
    fine-tuning) and fine-tuning restarts from those weights. Classes are recomputed from the same manifest and
    settings; a different class count means the data changed, so the old weights can't be used.
    """
    old = keras.models.load_model(OLD_BEST, compile=False)
    if len(old.weights) != len(model.weights):  # a different backbone (e.g. v1 B0 vs V2-S): nothing to reuse
        print(f"note: {OLD_BEST.name} is a different model architecture; ignoring it and starting fresh")
        return
    if old.output_shape[-1] != n_classes:
        raise SystemExit(f"old {OLD_BEST.name} has {old.output_shape[-1]} classes but the manifest gives {n_classes}; "
                         "start a fresh run (without --resume)")
    model.set_weights(old.get_weights())
    model.save_weights(LAST)
    shutil.copyfile(LAST, BEST)
    state["done"]["head"] = state["args"]["epochs_head"]
    state["best_val_accuracy"] = -1.0  # unknown: the first resumed epoch sets it
    state["best_at"] = f"old {OLD_BEST.name}"
    print(f"imported {OLD_BEST.name} from the previous script: head phase counted as done, fine-tuning continues from it")


def acc_str(state: dict) -> str:
    acc = state.get("best_val_accuracy", -1.0)
    return f"{acc:.3f}" if acc >= 0 else "unknown"


def load_state() -> dict | None:
    return json.loads(STATE.read_text()) if STATE.exists() else None


def save_state(state: dict) -> None:
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1))
    tmp.replace(STATE)  # atomic: a disconnect mid-write can't corrupt the state


class Progress(keras.callbacks.Callback):
    """After every epoch: save last weights + state; keep the best weights (val accuracy) across phases/sessions."""

    def __init__(self, state: dict, phase: str):
        super().__init__()
        self.state, self.phase = state, phase

    def on_epoch_end(self, epoch, logs=None):
        acc = float((logs or {}).get("val_accuracy", 0.0))
        tmp = EXPORT / "tmp.weights.h5"  # write then rename: a disconnect mid-save can't corrupt a checkpoint
        self.model.save_weights(tmp)
        if acc > self.state.get("best_val_accuracy", -1.0):
            shutil.copyfile(tmp, EXPORT / "tmp_best.weights.h5")
            (EXPORT / "tmp_best.weights.h5").replace(BEST)
            self.state["best_val_accuracy"] = acc
            self.state["best_at"] = f"{self.phase} epoch {epoch + 1}"
        tmp.replace(LAST)
        self.state["done"][self.phase] = epoch + 1
        save_state(self.state)
        print(f"  saved epoch {epoch + 1} ({self.phase}); best val_accuracy {acc_str(self.state)} at {self.state['best_at']}", flush=True)


def set_phase(model: keras.Model, base: keras.Model, phase: str, args, steps_per_epoch: int) -> None:
    """Freeze/unfreeze and compile for a phase. Phase 2 = full fine-tune except BatchNorm, cosine decay."""
    # Soft targets (distillation) already spread probability; otherwise smooth the labels a little.
    loss = keras.losses.CategoricalCrossentropy(label_smoothing=0.0 if args.teacher else 0.1)
    metrics = [keras.metrics.CategoricalAccuracy(name="accuracy"), keras.metrics.TopKCategoricalAccuracy(3, name="top3")]
    if phase == "head":
        base.trainable = False
        opt = keras.optimizers.AdamW(1e-3, weight_decay=1e-4)
    else:
        base.trainable = True
        for layer in base.layers:
            if isinstance(layer, keras.layers.BatchNormalization):
                layer.trainable = False
        lr = keras.optimizers.schedules.CosineDecay(1e-4, args.epochs_ft * steps_per_epoch, alpha=0.05)
        opt = keras.optimizers.AdamW(lr, weight_decay=1e-5)
    if args.mixed_precision:
        opt = keras.mixed_precision.LossScaleOptimizer(opt)
    model.compile(optimizer=opt, loss=loss, metrics=metrics)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backbone", choices=sorted(BACKBONES), default="s", help="s = EfficientNetV2-S (D-035), b0 = small")
    ap.add_argument("--img", type=int, default=None, help="input size (default: 300 for s, 260 for b0)")
    ap.add_argument("--batch", type=int, default=None, help="default: 32 for s, 48 for b0")
    ap.add_argument("--teacher", action="store_true", help=f"distill from {TEACHER_NPZ.name} (python -m kyd_ml.teacher)")
    ap.add_argument("--prepare-only", action="store_true", help=f"pick classes (+ dog gate) and write {CLASSES_JSON.name}")
    ap.add_argument("--epochs-head", type=int, default=None, help="default 4 (or the saved run's value)")
    ap.add_argument("--epochs-ft", type=int, default=None, help="default 16 (or the saved run's value)")
    ap.add_argument("--max-per-class", type=int, default=600, help="cap dominant breeds in the train split")
    ap.add_argument("--min-per-breed", type=int, default=MIN_PER_BREED,
                    help="breeds with fewer training photos are left out (D-035: as low as we can still test)")
    ap.add_argument("--clean", action="store_true", help="drop non-dog images using an ImageNet model")
    ap.add_argument("--resume", action="store_true", help="continue from export/train_state.json if present")
    ap.add_argument("--export-only", action="store_true", help="skip training: evaluate + export the best checkpoint")
    ap.add_argument("--mixed-precision", action="store_true", help="float16 compute on GPU (about 2x faster on a T4)")
    args = ap.parse_args()
    args.img = args.img or BACKBONES[args.backbone][1]
    args.batch = args.batch or BACKBONES[args.backbone][2]

    if args.mixed_precision:
        keras.mixed_precision.set_global_policy("mixed_float16")
    EXPORT.mkdir(exist_ok=True)
    state = load_state() if (args.resume or args.export_only) and not args.prepare_only else None
    if args.export_only and not ((state and BEST.exists()) or OLD_BEST.exists()):
        raise SystemExit("--export-only: no checkpoint yet (export/train_state.json + best.weights.h5). Train first.")
    if state and not args.export_only and not args.prepare_only:
        # A saved run with a different model or data setup (e.g. the v1 B0 run) is archived, not resumed.
        saved = {"backbone": "b0", "teacher": False, **state["args"]}
        changed = [k for k in ("backbone", "teacher", "img", "min_per_breed", "clean") if saved.get(k) != getattr(args, k)]
        if changed:
            archive = EXPORT / f"archive_{saved['backbone']}_{len(state['classes'])}cls"
            archive.mkdir(exist_ok=True)
            for f in (STATE, LAST, BEST):
                if f.exists():
                    f.replace(archive / f.name)
            print(f"settings changed ({', '.join(changed)}): saved run moved to {archive}; starting a new run")
            state = None
    if state:
        # Settings that change the model or the classes must match the saved run.
        for k in ("img", "min_per_breed", "max_per_class", "clean", "backbone", "teacher"):
            if k in state["args"] and state["args"][k] != getattr(args, k):
                print(f"note: keeping the saved run's {k}={state['args'][k]} (not {getattr(args, k)})")
                setattr(args, k, state["args"][k])
        # Epoch targets: keep the saved run's unless new ones are passed (e.g. to train longer).
        for k, d in (("epochs_head", 4), ("epochs_ft", 16)):
            if getattr(args, k) is None:
                setattr(args, k, state["args"].get(k, d))
        print(f"resuming: head {state['done']['head']}/{args.epochs_head}, fine-tune {state['done']['ft']}/{args.epochs_ft} epochs done; "
              f"best val_accuracy {acc_str(state)}")
    if not state:
        args.epochs_head = 4 if args.epochs_head is None else args.epochs_head
        args.epochs_ft = (24 if args.backbone == "s" else 16) if args.epochs_ft is None else args.epochs_ft
    if not state and not args.export_only and not args.prepare_only:
        for f in (STATE, LAST, BEST):
            f.unlink(missing_ok=True)  # a fresh run must not mix with an old run's checkpoints

    df = pd.read_csv(DATA / "manifest.csv")
    taxonomy = {t["id"]: t for t in json.loads((DATA / "taxonomy.json").read_text())}

    if args.clean:
        cache = DATA / "dog_gate.csv"
        gate = pd.read_csv(cache) if cache.exists() else pd.DataFrame({"path": [], "dog": []})
        new = df.loc[~df["path"].isin(gate["path"]), "path"].tolist()
        if new:  # photos added since the last check (e.g. a new Wikimedia fill): check those too, then cache
            print(f"dog gate: checking {len(new)} new images ({len(gate)} cached)")
            gate = pd.concat([gate, pd.DataFrame({"path": new, "dog": dog_gate([str(DATA / p) for p in new])})])
            gate.to_csv(cache, index=False)
        df = df.merge(gate, on="path")
        before = len(df)
        df = df[df["dog"] >= 0.25]
        print(f"dog gate removed {before - len(df)} of {before} images")

    if state:
        classes = state["classes"]  # same output layer as the saved weights, even if the manifest changed
        missing = sorted(set(classes) - set(df["breed_id"]))
        if missing:
            raise SystemExit(f"saved classes missing from the manifest: {missing[:10]}… (start a fresh run)")
    else:
        train_counts = Counter(df[df.split == "train"]["breed_id"])
        classes = sorted(b for b, n in train_counts.items() if n >= args.min_per_breed)
    if not classes:
        raise SystemExit(f"no breed has >= {args.min_per_breed} training images: check data/manifest.csv or --min-per-breed")
    class_index = {b: i for i, b in enumerate(classes)}
    df = df[df["breed_id"].isin(classes)]
    print(f"{len(classes)} classes, {len(df)} images")
    if args.prepare_only:
        CLASSES_JSON.write_text(json.dumps({"classes": classes, "min_per_breed": args.min_per_breed, "clean": args.clean,
                                            "paths": sorted(df["path"])}, indent=0))
        print(f"wrote {CLASSES_JSON} ({len(classes)} classes); next: python -m kyd_ml.teacher")
        return

    # Class balance: cap big classes, then weight the rest by 1/sqrt(count).
    tr = df[df.split == "train"]
    tr = tr.sample(frac=1, random_state=0).groupby("breed_id").head(args.max_per_class)
    counts = Counter(tr["breed_id"])
    raw_w = {class_index[b]: 1 / math.sqrt(n) for b, n in counts.items()}
    mean_w = sum(raw_w.values()) / len(raw_w)
    class_weight = {k: v / mean_w for k, v in raw_w.items()}
    steps_per_epoch = math.ceil(len(tr) / args.batch)

    soft = teacher_targets(tr, classes) if args.teacher else None
    train_ds = make_ds(tr, class_index, args.img, args.batch, train=True, soft=soft)
    val_ds = make_ds(df[df.split == "val"], class_index, args.img, args.batch, train=False)
    test_df = df[df.split == "test"]
    if test_df.empty:  # only happens on tiny smoke-test datasets
        print("WARNING: empty test split; evaluating on val instead")
        test_df = df[df.split == "val"]
    test_ds = make_ds(test_df, class_index, args.img, args.batch, train=False)

    model, base = build_model(len(classes), args.img, args.backbone)
    if state is None:
        state = {"classes": classes, "done": {"head": 0, "ft": 0},
                 "args": {k: getattr(args, k) for k in ("img", "min_per_breed", "max_per_class", "clean", "backbone", "teacher",
                                                        "epochs_head", "epochs_ft")}}
        if OLD_BEST.exists() and (args.resume or args.export_only):
            import_old_checkpoint(model, state, len(classes))
        save_state(state)

    state["args"].update(epochs_head=args.epochs_head, epochs_ft=args.epochs_ft)
    if not args.export_only:
        # Phase 1: train the new head only. Phase 2: fine-tune everything except BatchNorm.
        for phase, epochs in (("head", args.epochs_head), ("ft", args.epochs_ft)):
            done = state["done"][phase]
            if done >= epochs:
                continue
            set_phase(model, base, phase, args, steps_per_epoch)
            if LAST.exists():
                model.load_weights(LAST)  # continue from the last finished epoch (any phase)
            if phase == "ft" and done:
                model.optimizer.iterations.assign(done * steps_per_epoch)  # keep the cosine schedule on track
            callbacks = [Progress(state, phase)]
            if phase == "ft":
                callbacks.append(keras.callbacks.EarlyStopping(monitor="val_accuracy", patience=4))
            model.fit(train_ds, validation_data=val_ds, epochs=epochs, initial_epoch=done,
                      class_weight=class_weight, callbacks=callbacks)
            if phase == "ft" and state["done"]["ft"] < epochs:
                state["done"]["ft"] = epochs  # early-stopped: count fine-tuning as finished
                save_state(state)

    # The shipped model is always the best checkpoint (val accuracy), not just the last epoch. Rebuild it in
    # float32: TFLite can't convert mixed-precision (float16) convolutions; saved weights are float32 anyway.
    keras.mixed_precision.set_global_policy("float32")
    model, _ = build_model(len(classes), args.img, args.backbone)
    model.load_weights(BEST)
    print(f"using best checkpoint: val_accuracy {acc_str(state)} at {state['best_at']}")
    finished = state["done"]["head"] >= args.epochs_head and state["done"]["ft"] >= args.epochs_ft
    train_photos = Counter(df[df.split == "train"]["breed_id"])
    evaluate_and_export(model, classes, class_index, taxonomy, test_df, test_ds, args, state, finished, train_photos)


def group_lines(per_class: dict, limited: set, y, class_index: dict) -> list[str]:
    """Accuracy for well-covered vs limited-data breeds (D-035), so adding rare breeds can't hide a regression."""
    out = []
    for label, group in (("well-covered", [c for c in per_class if c not in limited]), (f"limited (<{LIMITED_BELOW} train photos)", [c for c in per_class if c in limited])):
        n = sum(int((y == class_index[c]).sum()) for c in group)
        if not n:
            continue
        acc = sum(per_class[c] * int((y == class_index[c]).sum()) for c in group) / n
        out.append(f"- {label}: {len(group)} breeds, accuracy **{acc:.3f}** on {n} test images")
    return out


def evaluate_and_export(model, classes, class_index, taxonomy, test_df, test_ds, args, state, finished: bool,
                        train_photos: Counter | None = None) -> None:
    train_photos = train_photos or Counter()
    limited = {c for c in classes if train_photos.get(c, 0) < LIMITED_BELOW}
    # ---- evaluation ----
    probs = model.predict(test_ds, verbose=0)
    y = np.array([class_index[b] for b in test_df["breed_id"]])
    pred = probs.argmax(1)
    top3 = np.argsort(-probs, 1)[:, :3]
    top1_acc = float((pred == y).mean())
    top3_acc = float(np.mean([y[i] in top3[i] for i in range(len(y))]))
    confusions = Counter((classes[a], classes[b]) for a, b in zip(y, pred) if a != b)
    per_class = {
        c: float((pred[y == i] == i).mean()) for i, c in enumerate(classes) if (y == i).any()
    }
    progress = (f"- training: head {state['done']['head']}/{args.epochs_head}, fine-tune {state['done']['ft']}/{args.epochs_ft} epochs"
                + ("" if finished else " · **PARTIAL: training not finished**")
                + f" · best checkpoint: {state['best_at']} (val {acc_str(state)})")
    lines = [
        "# Breed model evaluation (held-out test split)",
        "",
        f"- classes: {len(classes)} · test images: {len(y)}",
        f"- top-1 accuracy: **{top1_acc:.3f}** · top-3 accuracy: **{top3_acc:.3f}**",
        progress,
        *group_lines(per_class, limited, y, class_index),
        "",
        "## Most confused pairs (true → predicted)",
        "",
        *[f"- {a} → {b}: {n}" for (a, b), n in confusions.most_common(30)],
        "",
        "## Weakest breeds",
        "",
        *[f"- {c}: {acc:.2f} (n={int((y == class_index[c]).sum())})" for c, acc in sorted(per_class.items(), key=lambda kv: kv[1])[:30]],
    ]
    (EXPORT / "eval_report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:5]))

    # ---- export ----
    # Fixed [1, H, W, 3] float32 input (0..255) → softmax; matches lib/breed/tfliteClassifier.ts.
    archive = keras.export.ExportArchive()
    archive.track(model)
    archive.add_endpoint(
        "serve",
        lambda x: model(x, training=False),
        input_signature=[tf.TensorSpec([1, args.img, args.img, 3], tf.float32)],
    )
    archive.write_out(str(EXPORT / "saved_model"))
    converter = tf.lite.TFLiteConverter.from_saved_model(str(EXPORT / "saved_model"))
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    converter.target_spec.supported_types = [tf.float16]
    (EXPORT / "breed_model.tflite").write_bytes(converter.convert())
    labels = [
        {"id": c, "name": taxonomy[c]["name"], "kind": taxonomy[c]["kind"], "parents": taxonomy[c]["parents"],
         "train_images": int(train_photos.get(c, 0)), **({"limited": True} if c in limited else {})}
        for c in classes
    ]
    (EXPORT / "breed_labels.json").write_text(json.dumps({"input_size": args.img, "labels": labels}, indent=1))
    print(f"exported {EXPORT / 'breed_model.tflite'} and breed_labels.json" + ("" if finished else " (PARTIAL model: see eval_report.md)"))


if __name__ == "__main__":
    main()
