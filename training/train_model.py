#!/usr/bin/env python3
"""
Step 2 of training: MobileNetV2 transfer learning (train head, then fine-tune), then a held-out test report.
Outputs  models/leafguard_model.keras  and  models/classes.json  (+ models/reports/).
The saved model contains its own rescaling layer -> the server feeds raw 0..255 RGB pixels.
"""
import argparse
import json
import os
import re
import time
from pathlib import Path

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
import numpy as np
import tensorflow as tf
from tensorflow.keras import layers, models

ROOT = Path(__file__).resolve().parent.parent
DATA, MODELS, LOGS = ROOT / "data" / "processed", ROOT / "models", ROOT / "logs"


def parse_label(name):
    """'Tomato___Early_blight' -> ('Tomato', 'Early blight', healthy=False)"""
    if "___" in name:
        plant, dis = name.split("___", 1)
    elif "__" in name:
        plant, dis = name.split("__", 1)
    else:
        plant, _, dis = name.partition("_")
    clean = lambda s: re.sub(r"\s+", " ", s.replace("_", " ")).strip()
    plant, dis = clean(plant), clean(dis)
    healthy = "healthy" in dis.lower() or (not dis and "healthy" in plant.lower())
    if healthy:
        dis = "Healthy"
    elif dis:
        dis = dis[0].upper() + dis[1:]
    else:
        dis = "Unknown"
    return plant or "Unknown", dis, healthy


def build(n_classes, size, pretrained):
    base = tf.keras.applications.MobileNetV2(input_shape=(size, size, 3), include_top=False,
                                             weights="imagenet" if pretrained else None)
    base.trainable = False
    aug = tf.keras.Sequential([layers.RandomFlip("horizontal_and_vertical"), layers.RandomRotation(0.12),
                               layers.RandomZoom(0.15), layers.RandomContrast(0.15),
                               layers.RandomBrightness(0.15, value_range=(0, 255))], name="augment")
    inp = layers.Input((size, size, 3))
    x = aug(inp)
    x = layers.Rescaling(1.0 / 127.5, offset=-1.0, name="rescale")(x)   # same maths as MobileNetV2 preprocess_input
    x = base(x, training=False)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dropout(0.3)(x)
    out = layers.Dense(n_classes, activation="softmax")(x)
    return models.Model(inp, out), base


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=12, help="epochs for the classifier head")
    ap.add_argument("--finetune-epochs", type=int, default=8, help="epochs fine-tuning the top of MobileNetV2")
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--size", type=int, default=224)
    ap.add_argument("--no-pretrained", action="store_true", help="skip ImageNet weights (offline smoke tests only)")
    a = ap.parse_args()

    for s in ("train", "validation", "test"):
        if not (DATA / s).exists():
            raise SystemExit("Run  python training/prepare_dataset.py  first.")
    names = sorted(d.name for d in (DATA / "train").iterdir() if d.is_dir())
    size = (a.size, a.size)
    kw = dict(image_size=size, batch_size=a.batch, label_mode="categorical", class_names=names)
    train = tf.keras.utils.image_dataset_from_directory(DATA / "train", seed=42, **kw)
    val = tf.keras.utils.image_dataset_from_directory(DATA / "validation", shuffle=False, **kw)
    test = tf.keras.utils.image_dataset_from_directory(DATA / "test", shuffle=False, **kw)

    counts = np.array([len(list((DATA / "train" / n).glob("*"))) for n in names], dtype=np.float64)
    cw = {i: float(counts.sum() / (len(names) * c)) for i, c in enumerate(counts)}   # balance rare classes
    AT = tf.data.AUTOTUNE
    train, val, test = train.prefetch(AT), val.prefetch(AT), test.prefetch(AT)

    model, base = build(len(names), a.size, not a.no_pretrained)
    es = lambda p: tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=p, restore_best_weights=True)
    LOGS.mkdir(exist_ok=True)

    print("\n=== Stage 1: training classifier head ===")
    model.compile(tf.keras.optimizers.Adam(1e-3), loss="categorical_crossentropy", metrics=["accuracy"])
    model.fit(train, validation_data=val, epochs=a.epochs, class_weight=cw, callbacks=[es(3)])

    if a.finetune_epochs > 0:
        print("\n=== Stage 2: fine-tuning top MobileNetV2 layers ===")
        base.trainable = True
        for l in base.layers[:-30]:
            l.trainable = False
        for l in base.layers:
            if isinstance(l, layers.BatchNormalization):
                l.trainable = False
        model.compile(tf.keras.optimizers.Adam(1e-5), loss="categorical_crossentropy", metrics=["accuracy"])
        model.fit(train, validation_data=val, epochs=a.finetune_epochs, class_weight=cw, callbacks=[es(3)])

    print("\n=== Held-out test evaluation ===")
    y_true, y_pred = [], []
    for xb, yb in test:
        y_pred += np.argmax(model(xb, training=False).numpy(), axis=1).tolist()
        y_true += np.argmax(yb.numpy(), axis=1).tolist()
    y_true, y_pred = np.array(y_true), np.array(y_pred)
    acc = float((y_true == y_pred).mean())
    print("Test accuracy: %.2f%%  (%d images)" % (acc * 100, len(y_true)))

    from sklearn.metrics import classification_report, confusion_matrix
    rep_dir = MODELS / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)
    labels = list(range(len(names)))
    (rep_dir / "classification_report.txt").write_text(
        classification_report(y_true, y_pred, labels=labels, target_names=names, zero_division=0), encoding="utf-8")
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(max(6, len(names) * .6), max(5, len(names) * .6)))
        ax.imshow(cm, cmap="Greens")
        ax.set_xticks(labels); ax.set_yticks(labels)
        ax.set_xticklabels(names, rotation=90, fontsize=7); ax.set_yticklabels(names, fontsize=7)
        ax.set_xlabel("Predicted"); ax.set_ylabel("True"); ax.set_title("Confusion matrix (test set)")
        fig.tight_layout(); fig.savefig(rep_dir / "confusion_matrix.png", dpi=140); plt.close(fig)
    except Exception as e:
        print("(confusion matrix image skipped: %s)" % e)

    MODELS.mkdir(exist_ok=True)
    model.save(MODELS / "leafguard_model.keras")
    classes = []
    for i, n in enumerate(names):
        plant, dis, healthy = parse_label(n)
        classes.append({"class_id": i, "class_name": n, "plant": plant, "disease": dis, "healthy": healthy})
    meta = {"version": 1, "input_size": [a.size, a.size], "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "preprocessing": "built-in Rescaling to [-1,1]; feed raw 0-255 RGB", "test_accuracy": acc,
            "test_images": int(len(y_true)), "classes": classes}
    (MODELS / "classes.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("\nSaved models/leafguard_model.keras + models/classes.json")
    print("Reports in models/reports/.  Now start the server:  python server/app.py")


if __name__ == "__main__":
    main()
