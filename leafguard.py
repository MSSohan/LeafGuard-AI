#!/usr/bin/env python3
"""
LeafGuard AI launcher - same commands on Windows (any version), Linux and macOS.
Always uses the Python that runs it, so an activated venv is respected.

  python leafguard.py check      check Python version + installed packages
  python leafguard.py ip         show this computer's IP and write it to firmware config.h
  python leafguard.py server     start the AI server  (extra args pass through, e.g. --write-config)
  python leafguard.py prepare    clean + split the dataset in data/raw
  python leafguard.py train      train the model (run prepare first)
  python leafguard.py all        prepare + train
"""
import importlib.util
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = {
    "server": "server/app.py",
    "ip": "tools/set_esp32_ip.py",
    "prepare": "training/prepare_dataset.py",
    "train": "training/train_model.py",
}


def check(verbose=True):
    ok = True
    v = sys.version_info
    bits = 64 if sys.maxsize > 2 ** 32 else 32
    if verbose:
        print("OS      :", platform.platform())
        print("Python  : %d.%d.%d (%d-bit)  [%s]" % (v[0], v[1], v[2], bits, sys.executable))
    if v < (3, 9) or bits != 64:
        print("[X] Need 64-bit Python 3.10, 3.11 or 3.12 (TensorFlow does not support this one).")
        ok = False
    elif v >= (3, 13) and verbose:
        print("[!] Python 3.13+ may not have TensorFlow wheels yet. If install fails, use 3.10-3.12.")
    for mod, pip in (("flask", "flask"), ("PIL", "Pillow"), ("numpy", "numpy"), ("requests", "requests"),
                     ("tensorflow", "tensorflow"), ("sklearn", "scikit-learn"), ("matplotlib", "matplotlib")):
        found = importlib.util.find_spec(mod) is not None
        if verbose:
            print("  %-12s %s" % (pip, "OK" if found else "MISSING  -> pip install -r requirements.txt"))
        if not found and mod in ("flask", "PIL", "numpy", "requests"):
            ok = False
    return ok


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    rest = sys.argv[2:]
    if cmd == "check":
        sys.exit(0 if check() else 1)
    if cmd == "all":
        for c in ("prepare", "train"):
            rc = subprocess.call([sys.executable, str(ROOT / SCRIPTS[c])] + (rest if c == "prepare" else []))
            if rc:
                sys.exit(rc)
        return
    if cmd in SCRIPTS:
        if not check(verbose=False):
            print("Problem found. Run:  python leafguard.py check")
            sys.exit(1)
        sys.exit(subprocess.call([sys.executable, str(ROOT / SCRIPTS[cmd])] + rest))
    print(__doc__)
    sys.exit(0 if not cmd else 2)


if __name__ == "__main__":
    main()
