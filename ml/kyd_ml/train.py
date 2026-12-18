"""
Fine-tune a breed classifier on data/manifest.csv and export it for the app.

    python -m kyd_ml.train [--img 260] [--epochs-head 4] [--epochs-ft 16] [--clean]

Designed for a free Colab GPU (see ml/train_colab.ipynb). Requires: tensorflow>=2.16, pandas.

Pipeline
  1. (--clean) drop photos that an ImageNet model doesn't think contain a dog (drawings, people, logos)
  2. classes = breeds with >= --min-per-breed training images (taxonomy.json "trainable")
  3. class-balanced training: per-class cap + inverse-sqrt class weights, so Labradors don't dominate
  4. EfficientNetV2-B0 (ImageNet weights), head-only warm-up, then full fine-tune
  5. evaluate on the held-out test split: top-1/top-3, per-class accuracy, most-confused pairs
  6. export TFLite (float16 weights, float32 input 0..255) + labels JSON -> ml/export/
"""
from __future__ import annotations

import argparse
import json
import math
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


def make_ds(df: pd.DataFrame, class_index: dict[str, int], size: int, batch: int, train: bool) -> tf.data.Dataset:
    paths = [str(DATA / p) for p in df["path"]]
    labels = [class_index[b] for b in df["breed_id"]]
    ds = tf.data.Dataset.from_tensor_slices((paths, labels))
    if train:
        ds = ds.shuffle(len(paths), reshuffle_each_iteration=True)
    ds = ds.map(lambda p, y: (load_image(p, size), y), num_parallel_calls=tf.data.AUTOTUNE).batch(batch)
    if train:
        # Augment in the input pipeline (not in the model) so the exported TFLite model stays clean.
        aug = keras.Sequential(
            [
                keras.layers.RandomFlip("horizontal"),
                keras.layers.RandomRotation(0.06),
                keras.layers.RandomZoom((-0.25, 0.1)),
                keras.layers.RandomTranslation(0.08, 0.08),
                keras.layers.RandomContrast(0.15),
                keras.layers.RandomBrightness(0.15, value_range=(0, 255)),
            ],
            name="augment",
        )
        ds = ds.map(lambda x, y: (tf.clip_by_value(aug(x, training=True), 0, 255), y), num_parallel_calls=tf.data.AUTOTUNE)
    return ds.prefetch(tf.data.AUTOTUNE)


def build_model(n_classes: int, size: int) -> tuple[keras.Model, keras.Model]:
    base = keras.applications.EfficientNetV2B0(
        include_top=False, weights="imagenet", include_preprocessing=True, input_shape=(size, size, 3)
    )
    inp = keras.Input((size, size, 3))
    x = base(inp, training=False)
    x = keras.layers.GlobalAveragePooling2D()(x)
    x = keras.layers.Dropout(0.3)(x)
    out = keras.layers.Dense(n_classes, activation="softmax", dtype="float32")(x)
    return keras.Model(inp, out), base


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--img", type=int, default=260)
    ap.add_argument("--batch", type=int, default=48)
    ap.add_argument("--epochs-head", type=int, default=4)
    ap.add_argument("--epochs-ft", type=int, default=16)
    ap.add_argument("--max-per-class", type=int, default=600, help="cap dominant breeds in the train split")
    ap.add_argument("--min-per-breed", type=int, default=60)
    ap.add_argument("--clean", action="store_true", help="drop non-dog images using an ImageNet model")
    args = ap.parse_args()

    df = pd.read_csv(DATA / "manifest.csv")
    taxonomy = {t["id"]: t for t in json.loads((DATA / "taxonomy.json").read_text())}

    if args.clean:
        cache = DATA / "dog_gate.csv"
        if cache.exists():
            gate = pd.read_csv(cache)
        else:
            gate = pd.DataFrame({"path": df["path"], "dog": dog_gate([str(DATA / p) for p in df["path"]])})
            gate.to_csv(cache, index=False)
        df = df.merge(gate, on="path")
        before = len(df)
        df = df[df["dog"] >= 0.25]
        print(f"dog gate removed {before - len(df)} of {before} images")

    train_counts = Counter(df[df.split == "train"]["breed_id"])
    classes = sorted(b for b, n in train_counts.items() if n >= args.min_per_breed)
    class_index = {b: i for i, b in enumerate(classes)}
    df = df[df["breed_id"].isin(classes)]
    print(f"{len(classes)} classes, {len(df)} images")

    # Class balance: cap big classes, then weight the rest by 1/sqrt(count).
    tr = df[df.split == "train"]
    tr = tr.sample(frac=1, random_state=0).groupby("breed_id").head(args.max_per_class)
    counts = Counter(tr["breed_id"])
    raw_w = {class_index[b]: 1 / math.sqrt(n) for b, n in counts.items()}
    mean_w = sum(raw_w.values()) / len(raw_w)
    class_weight = {k: v / mean_w for k, v in raw_w.items()}

    train_ds = make_ds(tr, class_index, args.img, args.batch, train=True)
    val_ds = make_ds(df[df.split == "val"], class_index, args.img, args.batch, train=False)
    test_df = df[df.split == "test"]
    if test_df.empty:  # only happens on tiny smoke-test datasets
        print("WARNING: empty test split; evaluating on val instead")
        test_df = df[df.split == "val"]
    test_ds = make_ds(test_df, class_index, args.img, args.batch, train=False)

    model, base = build_model(len(classes), args.img)
    loss = keras.losses.SparseCategoricalCrossentropy()
    metrics = ["accuracy", keras.metrics.SparseTopKCategoricalAccuracy(3, name="top3")]
    EXPORT.mkdir(exist_ok=True)
    ckpt = keras.callbacks.ModelCheckpoint(str(EXPORT / "best.keras"), monitor="val_accuracy", save_best_only=True)

    # Phase 1: train the new head only.
    base.trainable = False
    model.compile(optimizer=keras.optimizers.AdamW(1e-3, weight_decay=1e-4), loss=loss, metrics=metrics)
    model.fit(train_ds, validation_data=val_ds, epochs=args.epochs_head, class_weight=class_weight)

    # Phase 2: fine-tune everything except BatchNorm, with cosine decay.
    base.trainable = True
    for layer in base.layers:
        if isinstance(layer, keras.layers.BatchNormalization):
            layer.trainable = False
    steps = args.epochs_ft * max(1, len(tr) // args.batch)
    lr = keras.optimizers.schedules.CosineDecay(1e-4, steps, alpha=0.05)
    model.compile(optimizer=keras.optimizers.AdamW(lr, weight_decay=1e-5), loss=loss, metrics=metrics)
    model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=args.epochs_ft,
        class_weight=class_weight,
        callbacks=[ckpt, keras.callbacks.EarlyStopping(monitor="val_accuracy", patience=4, restore_best_weights=True)],
    )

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
    lines = [
        "# Breed model evaluation (held-out test split)",
        "",
        f"- classes: {len(classes)} · test images: {len(y)}",
        f"- top-1 accuracy: **{top1_acc:.3f}** · top-3 accuracy: **{top3_acc:.3f}**",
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
        {"id": c, "name": taxonomy[c]["name"], "kind": taxonomy[c]["kind"], "parents": taxonomy[c]["parents"]}
        for c in classes
    ]
    (EXPORT / "breed_labels.json").write_text(json.dumps({"input_size": args.img, "labels": labels}, indent=1))
    print(f"exported {EXPORT / 'breed_model.tflite'} and breed_labels.json")


if __name__ == "__main__":
    main()
