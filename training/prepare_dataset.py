#!/usr/bin/env python3
"""
Step 1 of training: clean + split the raw images.

Put one folder per class inside  data/raw/  e.g.
    data/raw/Tomato___Early_blight/*.jpg
    data/raw/Tomato___healthy/*.jpg
Folder names become the class names (format  Plant___Disease  or  Plant_Disease).

Default: every sub-folder of data/raw is a class (auto-discovered).
Optional: --plan classes_plan.csv  maps specific source folders to class names
          (classes whose folder is missing are skipped with a warning).

Result: data/processed/{train,validation,test}/<class>/  (70/15/15, exact duplicates removed)
"""
import argparse
import csv
import hashlib
import json
import random
import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT, LOGS = ROOT / "data" / "raw", ROOT / "data" / "processed", ROOT / "logs"
EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def readable(p):
    try:
        with Image.open(p) as im:
            im.verify()
        return True
    except Exception:
        return False


def images_in(folder):
    return sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in EXT)


def discover(plan):
    if plan:
        rows = list(csv.DictReader(Path(plan).open(encoding="utf-8-sig")))
        return [(r["class_name"].strip(), RAW / r["source_folder"].strip()) for r in rows]
    if not RAW.exists():
        return []
    return [(d.name, d) for d in sorted(RAW.iterdir()) if d.is_dir()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", help="optional CSV with columns class_name,source_folder")
    ap.add_argument("--max-per-class", type=int, default=0, help="cap images per class (0 = no cap)")
    ap.add_argument("--min-images", type=int, default=20, help="skip classes with fewer usable images")
    a = ap.parse_args()
    random.seed(42)

    classes = discover(a.plan)
    if not classes:
        sys.exit("No class folders found in %s. Add data first (see README, step 3)." % RAW)
    if OUT.exists():
        shutil.rmtree(OUT)
    for s in ("train", "validation", "test"):
        (OUT / s).mkdir(parents=True)
    LOGS.mkdir(exist_ok=True)

    seen, summary, manifest = set(), [], []
    for name, folder in classes:
        if not folder.exists():
            print("[skip] %-34s folder not found: %s" % (name, folder.name))
            summary.append({"class": name, "status": "MISSING_FOLDER"})
            continue
        files = images_in(folder)
        usable = []
        for p in files:
            if not readable(p):
                print("  corrupt image skipped:", p)
                continue
            h = sha(p)
            if h in seen:
                continue
            seen.add(h)
            usable.append((p, h))
        random.shuffle(usable)
        if a.max_per_class:
            usable = usable[:a.max_per_class]
        n = len(usable)
        if n < a.min_images:
            print("[skip] %-34s only %d usable images (need >= %d)" % (name, n, a.min_images))
            summary.append({"class": name, "usable": n, "status": "TOO_FEW"})
            continue
        i1, i2 = int(.70 * n), int(.85 * n)
        parts = {"train": usable[:i1], "validation": usable[i1:i2], "test": usable[i2:]}
        for split, items in parts.items():
            dest = OUT / split / name
            dest.mkdir(parents=True, exist_ok=True)
            for k, (src, h) in enumerate(items):
                tgt = dest / ("%s_%05d%s" % (name, k, src.suffix.lower()))
                shutil.copy2(src, tgt)
                manifest.append([tgt.relative_to(ROOT).as_posix(), split, name, h, str(src)])
        summary.append({"class": name, "found": len(files), "usable": n, "train": len(parts["train"]),
                        "validation": len(parts["validation"]), "test": len(parts["test"]), "status": "OK"})
        print("[ ok ] %-34s %5d images  (train %d / val %d / test %d)" %
              (name, n, len(parts["train"]), len(parts["validation"]), len(parts["test"])))

    with (LOGS / "dataset_manifest.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["filepath", "split", "class_name", "sha256", "source_file"])
        w.writerows(manifest)
    (LOGS / "dataset_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    ok = [s for s in summary if s.get("status") == "OK"]
    print("\n%d classes ready. Summary: logs/dataset_summary.json" % len(ok))
    if len(ok) < 2:
        sys.exit("Need at least 2 usable classes to train.")
    print("Next:  python training/train_model.py")


if __name__ == "__main__":
    main()
