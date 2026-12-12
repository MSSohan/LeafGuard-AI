#!/usr/bin/env python3
"""
LeafGuard AI - server
  * Receives leaf photos from the ESP32-CAM (raw image/jpeg POST or multipart field "image")
  * Classifies them with the trained MobileNetV2 model
  * Serves a live dashboard and can trigger the ESP32-CAM remotely ("Capture now")
Run:  python server/app.py        (add --write-config to auto-fill the IP in the firmware)
"""
import argparse
import io
import json
import os
import sys
import threading
import time
import uuid
from pathlib import Path

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import numpy as np
import requests
from flask import Flask, abort, jsonify, request, send_from_directory
from PIL import Image, UnidentifiedImageError

import advice
import netutil

try:  # avoid UnicodeEncodeError on odd Windows consoles
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass

MODEL_PATH = ROOT / "models" / "leafguard_model.keras"
META_PATH = ROOT / "models" / "classes.json"
CAPTURES = ROOT / "captures"
HISTORY_FILE = CAPTURES / "history.jsonl"
CONFIG_H = ROOT / "firmware" / "LeafGuardCam" / "config.h"
CAPTURES.mkdir(exist_ok=True)

CONF_THRESHOLD = float(os.environ.get("CONF_THRESHOLD", "0.70"))   # below this => "uncertain"
DEVICE_PORT = int(os.environ.get("DEVICE_PORT", "80"))              # ESP32 web server port
DEVICE_TIMEOUT_S = 75                                               # camera "online" window

app = Flask(__name__, static_folder=str(HERE / "static"), static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024

MODEL = None
CLASSES = []
MODEL_INFO = {"loaded": False, "message": "Model not loaded"}
INFER_LOCK = threading.Lock()
HIST_LOCK = threading.Lock()
DEVICE = {"ip": None, "last_seen": 0.0}
SERVER_INFO = {"ip": None, "others": [], "port": 5000}


# ----------------------------------------------------------------- model
def load_model():
    global MODEL, CLASSES, MODEL_INFO
    if not MODEL_PATH.exists() or not META_PATH.exists():
        MODEL_INFO = {"loaded": False,
                      "message": "Model not trained yet. Run training (see README) so models/leafguard_model.keras exists."}
        return False
    try:
        import tensorflow as tf
        MODEL = tf.keras.models.load_model(MODEL_PATH, compile=False)
        meta = json.loads(META_PATH.read_text(encoding="utf-8"))
        if "classes" in meta:
            CLASSES = meta["classes"]
        else:  # tolerate older metadata with only class_names
            CLASSES = []
            for n in meta["class_names"]:
                plant, _, dis = n.partition("_")
                CLASSES.append({"class_name": n, "plant": plant, "disease": dis.replace("_", " ") or "Unknown",
                                "healthy": "healthy" in n.lower()})
        n_out = MODEL.output_shape[-1]
        if n_out != len(CLASSES):
            raise ValueError("model has %d outputs but classes.json lists %d" % (n_out, len(CLASSES)))
        MODEL_INFO = {"loaded": True, "classes": len(CLASSES),
                      "test_accuracy": meta.get("test_accuracy"),
                      "message": "Model ready (%d classes)" % len(CLASSES)}
        return True
    except Exception as e:  # keep the server alive so the dashboard can explain the problem
        MODEL = None
        MODEL_INFO = {"loaded": False, "message": "Model failed to load: %s" % e}
        return False


def classify(img):
    """img: PIL RGB image. The model has its own rescaling layer -> feed raw 0..255 pixels."""
    x = np.asarray(img.resize((224, 224)), dtype=np.float32)[None, ...]
    with INFER_LOCK:
        probs = MODEL(x, training=False).numpy()[0]
    return probs


def build_result(img, probs):
    order = np.argsort(probs)[::-1]
    best = int(order[0])
    conf = float(probs[best])
    c = CLASSES[best]
    top = [{"label": ("%s - %s" % (CLASSES[int(i)]["plant"], CLASSES[int(i)]["disease"])),
            "confidence": round(float(probs[int(i)]) * 100, 1)} for i in order[:3]]
    if conf < CONF_THRESHOLD:
        return {"status": "unknown", "plant": "Unknown", "disease": "Uncertain - retake the photo",
                "confidence": round(conf * 100, 1), "class_name": c["class_name"], "top": top,
                "advice": "Hold the leaf flat, fill the frame, use bright even daylight and try again.",
                "message": "Low confidence (best guess: %s - %s)" % (c["plant"], c["disease"])}
    status = "healthy" if c.get("healthy") else "disease"
    return {"status": status, "plant": c["plant"], "disease": c["disease"],
            "confidence": round(conf * 100, 1), "class_name": c["class_name"], "top": top,
            "advice": advice.get_advice(c["plant"], c["disease"], status == "healthy"), "message": ""}


# ----------------------------------------------------------------- history
def save_history(rec):
    with HIST_LOCK:
        with HISTORY_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")


def read_history(limit=24):
    if not HISTORY_FILE.exists():
        return []
    with HIST_LOCK:
        lines = HISTORY_FILE.read_text(encoding="utf-8").splitlines()
    out = []
    for ln in lines[-limit:]:
        try:
            out.append(json.loads(ln))
        except ValueError:
            pass
    return out[::-1]  # newest first


def touch_device():
    if request.headers.get("X-Device", "").lower().startswith("leafguard"):
        DEVICE["ip"] = request.remote_addr
        DEVICE["last_seen"] = time.time()


# ----------------------------------------------------------------- routes
@app.after_request
def no_cache(resp):
    if request.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.get("/")
def dashboard():
    return app.send_static_file("index.html")


@app.get("/captures/<name>")
def captured_file(name):
    if not name.lower().endswith(".jpg"):
        abort(404)
    return send_from_directory(CAPTURES, name)


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "model_loaded": MODEL is not None})


@app.route("/api/hello", methods=["GET", "POST"])
def hello():
    """ESP32 heartbeat - lets the dashboard know the camera is online and where it lives."""
    touch_device()
    return jsonify({"ok": True, "model_loaded": MODEL is not None})


@app.post("/predict")
def predict():
    touch_device()
    t0 = time.time()
    data = None
    if request.mimetype.startswith("multipart/"):
        for field in ("image", "file"):
            if field in request.files:
                data = request.files[field].read()
                break
    else:  # raw bytes (ESP32 sends Content-Type: image/jpeg)
        data = request.get_data(parse_form_data=False)
    if not data:
        return jsonify({"status": "unknown", "error": "No image received"}), 400
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
        img = img.convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
        return jsonify({"status": "unknown", "error": "Invalid or truncated image"}), 400

    rid = time.strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:4]
    fname = rid + ".jpg"
    img.save(CAPTURES / fname, "JPEG", quality=92)

    if MODEL is None:
        res = {"status": "unknown", "plant": "Unknown", "disease": "Model not ready", "confidence": 0.0,
               "class_name": "", "top": [], "advice": "", "message": MODEL_INFO.get("message", "")}
    else:
        res = build_result(img, classify(img))
    res.update({"id": rid, "image": "/captures/" + fname, "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                "latency_ms": int((time.time() - t0) * 1000),
                "source": "esp32" if request.headers.get("X-Device", "").lower().startswith("leafguard") else "upload"})
    save_history(res)
    print("[%s] %-7s %s - %s (%.1f%%)  [%s, %d ms]" % (time.strftime("%H:%M:%S"), res["status"].upper(),
          res["plant"], res["disease"], res["confidence"], res["source"], res["latency_ms"]), flush=True)
    return jsonify(res)


@app.get("/api/state")
def state():
    hist = read_history()
    online = DEVICE["ip"] is not None and (time.time() - DEVICE["last_seen"]) < DEVICE_TIMEOUT_S
    return jsonify({
        "model": MODEL_INFO,
        "device": {"ip": DEVICE["ip"], "online": online,
                   "seen_ago_s": int(time.time() - DEVICE["last_seen"]) if DEVICE["ip"] else None},
        "server": SERVER_INFO,
        "threshold": CONF_THRESHOLD,
        "latest": hist[0] if hist else None,
        "history": hist,
    })


@app.post("/api/capture")
def capture_now():
    ip = DEVICE["ip"]
    if not ip:
        return jsonify({"ok": False, "error": "Camera has not connected yet. Power it on and check SERVER_IP."}), 409
    try:
        r = requests.get("http://%s:%d/capture" % (ip, DEVICE_PORT), timeout=4)
        return jsonify({"ok": r.status_code == 200})
    except requests.RequestException as e:
        return jsonify({"ok": False, "error": "Could not reach camera at %s (%s)" % (ip, e.__class__.__name__)}), 502


# ----------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="LeafGuard AI server")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", "5000")))
    ap.add_argument("--write-config", action="store_true",
                    help="write the detected IP into firmware/LeafGuardCam/config.h")
    args = ap.parse_args()

    primary, others = netutil.get_lan_ips()
    SERVER_INFO.update({"ip": primary, "others": others, "port": args.port})
    wrote = netutil.write_firmware_ip(primary, CONFIG_H) if (args.write_config and primary) else None
    netutil.print_banner(args.port, primary, others, wrote)

    print("Loading AI model (first start can take 10-30 s)...", flush=True)
    if load_model():
        print("[OK] %s" % MODEL_INFO["message"])
    else:
        print("[!] %s" % MODEL_INFO["message"])
        print("    The server still runs so you can test the ESP32 connection.")
    print()
    if primary:
        print(">>> ESP32 SERVER_IP = %s   (port %d)   -- waiting for photos..." % (primary, args.port))
    print()
    app.run(host=args.host, port=args.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
