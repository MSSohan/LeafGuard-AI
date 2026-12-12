#!/usr/bin/env python3
"""
Optional helper: download a public leaf-disease dataset from Kaggle into data/raw/ using kagglehub.
Needs:  pip install kagglehub   and a free Kaggle account (kaggle.com -> Settings -> API token).
Check each dataset's licence / terms before using it. Slugs can change - edit DATASETS if one fails.
Rice / chili / corn classes usually come from different datasets: add more slugs, or copy folders by hand.
"""
import shutil
import sys
from pathlib import Path

DATASETS = [
    "emmarex/plantdisease",          # PlantVillage-style (pepper, potato, tomato) - verify on kaggle.com
]
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"


def main():
    try:
        import kagglehub
    except ImportError:
        sys.exit("Run:  pip install kagglehub")
    RAW.mkdir(parents=True, exist_ok=True)
    for slug in DATASETS:
        print("Downloading", slug)
        src = Path(kagglehub.dataset_download(slug))
        # find the folder that directly contains the class folders (many sub-folders that hold images)
        best = src
        for d in [src] + [p for p in src.rglob("*") if p.is_dir()]:
            kids = [k for k in d.iterdir() if k.is_dir()]
            if len(kids) >= 3 and all(any(f.suffix.lower() in {".jpg", ".jpeg", ".png"} for f in k.iterdir()) for k in kids[:3]):
                best = d
                break
        for k in best.iterdir():
            if k.is_dir():
                shutil.copytree(k, RAW / k.name, dirs_exist_ok=True)
        print("  copied class folders from", best)
    print("Done. Check data/raw/, then run: python training/prepare_dataset.py")


if __name__ == "__main__":
    main()
