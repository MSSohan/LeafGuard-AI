# LeafGuard AI
**ESP32-CAM + AI leaf disease detector.** Press a button (or click *Capture now* on the dashboard) -> the ESP32-CAM
photographs the leaf -> your PC runs a MobileNetV2 model -> result appears in seconds on the dashboard, in the terminal,
in the Serial Monitor and on the green / red LEDs.

```
ESP32-CAM  --Wi-Fi (JPEG POST)-->  PC: Flask server + TensorFlow model  -->  Dashboard / LEDs / terminal
```

This package merges your three projects: the Windows training pipeline, the Flask dashboard project and the
GC2145 camera sketches (`leaf_roki`, `roki_camera`).

---
## 1. Install (Windows 11)
1. Install **Python 3.10, 3.11 or 3.12 (64-bit)** from python.org, tick *Add Python to PATH*.
2. Double-click **`setup_windows.bat`** (creates `.venv` and installs everything).
   Linux/macOS: `./setup_linux_mac.sh`

## 2. Start the server and get the IP  (this is the step you asked for)
Double-click **`run_server.bat`**. The terminal prints:

```
==================================================================
   LeafGuard AI  -  Plant Leaf Disease Detection Server
==================================================================
   >>> COMPUTER IP  :  192.168.1.23   <<<

   Put this in  firmware/LeafGuardCam/config.h  then flash ESP32-CAM:

       #define SERVER_IP   "192.168.1.23"
       #define SERVER_PORT 5000
   ...
```
* Copy that IP into `firmware/LeafGuardCam/config.h` (`SERVER_IP`), **or** run `run_server.bat --write-config` and it is written for you.
* If several adapters exist, the other IPs are listed too. Windows *Mobile Hotspot* is normally `192.168.137.1`.
* The same IP is also shown on the dashboard (*ESP32-CAM setup* box).
* The first time, Windows Firewall asks about Python -> **allow on Private networks**.
* If your router hands out a new IP later, update `config.h` and re-flash (tip: reserve a fixed IP for your PC in the router).

## 3. Train the model (needed for real predictions)
No trained model or dataset is included - I cannot download datasets or train on real leaf images here, and I will not invent results.
The server still starts without a model so you can test the ESP32 link (result = "Model not ready").

1. Get a leaf dataset (check its licence). PlantVillage-style data covers tomato / potato / pepper; **rice, corn and chili
   classes usually need other datasets** (your original 15-class plan is in `training/classes_plan.csv`).
   Optional helper: `pip install kagglehub` then `python training/download_dataset.py` (needs a free Kaggle API token).
2. Put one folder per class in `data/raw/`, e.g. `data/raw/Tomato___Early_blight/*.jpg`, `data/raw/Tomato___healthy/*.jpg`.
   Folder names become the labels (`Plant___Disease` or `Plant_Disease`). Every folder you add is used automatically.
   To use the fixed 15-class plan instead: `train_windows.bat --plan training\classes_plan.csv` (missing folders are skipped).
3. Double-click **`train_windows.bat`** (cleans/splits 70/15/15, trains, fine-tunes, tests).
   Outputs: `models/leafguard_model.keras`, `models/classes.json`, `models/reports/` (confusion matrix + per-class precision/recall).
4. Restart `run_server.bat` - the dashboard header shows *Model ready*.

**Tip:** lab datasets (PlantVillage) are clean photos on plain backgrounds; accuracy on real field leaves is usually lower.
Photos from your ESP32-CAM are saved in `captures/` - sort some into `data/raw/<class>/` and retrain to adapt the model to your camera.

## 4. Flash the ESP32-CAM
1. Arduino IDE -> install **esp32 by Espressif** board package. Board: **AI Thinker ESP32-CAM**, PSRAM: Enabled.
2. Open `firmware/LeafGuardCam/LeafGuardCam.ino`. Edit **`config.h`**: Wi-Fi name/password (2.4 GHz) and `SERVER_IP`.
3. Upload (GPIO0 to GND while flashing, then remove it and press RESET). Wiring: `docs/WIRING.md`.
4. Serial Monitor @ 115200 shows: ESP32 IP, `Server reachable: YES`, then every AI result.

Your camera is a **GC2145** (RGB565 -> JPEG in software); that is the default in `config.h`
(`CAMERA_SENSOR_RGB565 1`). Set it to `0` for a normal OV2640 board.

## 5. Use it
* Press the button on GPIO13, **or** open the dashboard and click **Capture now**, **or** set `AUTO_CAPTURE_INTERVAL_SEC` in `config.h`.
* LEDs: **green** = healthy, **red** = disease, **both blink** = uncertain / error.
* Dashboard: `http://127.0.0.1:5000` (phone on same Wi-Fi: `http://<computer ip>:5000`). Shows photo, plant, disease, confidence,
  top-3 guesses, care tips and history. *Test with a photo* lets you try the model without the camera.
* Terminal prints one line per scan, e.g. `[14:02:11] DISEASE Tomato - Early blight (93.4%)`.

## Folder map
| Path | What |
|---|---|
| `server/app.py` | Flask API + dashboard + IP banner (`/predict`, `/api/state`, `/api/capture`) |
| `training/` | `prepare_dataset.py`, `train_model.py`, `download_dataset.py`, `classes_plan.csv` |
| `firmware/LeafGuardCam/` | final ESP32-CAM sketch + `config.h` |
| `firmware/CameraCheck/` | your old `roki_camera` hardware test (optional) |
| `tools/` | `set_esp32_ip.py` (print + write IP without starting server), `test_api.py` |

## What changed while merging
* **Bug fixed:** the old pipeline server applied MobileNetV2 preprocessing *and* the trained model also had it built in,
  so images were preprocessed twice and predictions would be wrong. Now the model has one built-in rescaling layer and the server sends raw pixels.
* One server accepts both upload styles (raw `image/jpeg` from ESP32 and multipart `image`).
* Single trainer: auto-discovers any classes, removes duplicates, class-balancing, fine-tuning, test report.
* Firmware uses your working GC2145 settings (10 MHz XCLK, warm-up frames, `frame2jpg`), brownout line, button + LED logic, plus remote capture and heartbeat.
* Wi-Fi credentials are placeholders (your old sketches contained a real SSID/password - enter yours in `config.h`).

## Limits (please read)
* Closed-set classifier: it will name one of its trained classes even for a non-leaf, an unseen plant or a blurry photo. Results under 70% confidence are shown as *Uncertain* (change with env var `CONF_THRESHOLD`).
* An assistive tool, not a replacement for an agronomist. Care tips on the dashboard are generic.
* Development server for a trusted local network only - do not expose port 5000 to the internet.
* Hardware (ESP32 sketch, wiring, GC2145 on your board) could not be tested here; the server, training and the capture/trigger path were tested with a simulated camera.

## Troubleshooting
| Symptom | Fix |
|---|---|
| Serial: `Server reachable: NO` | Wrong `SERVER_IP`, different Wi-Fi, or firewall blocks port 5000 |
| Camera init failed / resets | Use stable 5V 2A, reseat ribbon, unplug red LED (GPIO15) |
| `EV-EOF-OVF` errors | In `LeafGuardCam.ino` change `FRAMESIZE_VGA` to `FRAMESIZE_CIF` |
| Dashboard says *Camera not connected* | ESP32 has not reached the server yet (check Serial Monitor) |
| *Capture now* fails | PC cannot reach the ESP32 IP on port 80 - same network / no client isolation |
