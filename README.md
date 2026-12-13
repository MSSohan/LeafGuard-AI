# LeafGuard AI
**ESP32-CAM + AI leaf disease detector.** Press a button (or click *Capture & analyse* on the dashboard) -> the ESP32-CAM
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

## 4. Flash the ESP32-CAM and set up its Wi-Fi
1. Arduino IDE -> install **esp32 by Espressif** board package. Board: **AI Thinker ESP32-CAM**, PSRAM: Enabled.
2. Open `firmware/LeafGuardCam/LeafGuardCam.ino` and upload (GPIO0 to GND while flashing, then remove it and press RESET). Wiring: `docs/WIRING.md`.
   You do **not** need to edit Wi-Fi details in the code any more (you still can in `config.h`).
3. **First start = setup hotspot.** With no saved Wi-Fi the camera creates a hotspot named **`LeafGuard-Setup-XXXX`** (open, no password;
   red/green LEDs alternate while in setup mode):
   * Connect your phone or laptop to it. The setup page opens by itself (or browse to `http://192.168.4.1`).
   * **Step 1** tap your Wi-Fi in the list of nearby networks (signal bars + lock icon; *Refresh* rescans; hidden network: type the name).
   * **Step 2** type the password - the **Show / Hide** button makes it visible or hidden.
   * **Step 3** type the **computer IP** printed in the server terminal (already pre-filled if you set it in `config.h`).
   * Tap **Connect**. The page shows progress, then "Camera is online" and whether the AI server was found. The camera restarts and joins your Wi-Fi.
     (If the page just says the hotspot closed, that is normal - the camera switched channel. Reconnect your phone to your Wi-Fi.)
4. Settings are saved in the ESP32 and used on every start. If the saved Wi-Fi is down, the hotspot appears again and the camera keeps retrying
   the saved Wi-Fi every 30 s while nobody is using the hotspot.
5. **Change only the computer IP:** edit `SERVER_IP` in `config.h` and upload again - an edited value always wins over the one saved earlier.
   **Change Wi-Fi or computer IP without code:** hold the button for 3 seconds while powering on / pressing RESET (both LEDs blink 3x = erased), then repeat step 3.
6. Serial Monitor @ 115200 shows the hotspot name, the camera IP, `Server reachable: YES/NO` and every AI result.

Optional: set `AP_PASSWORD` in `config.h` (8+ characters) to protect the setup hotspot. The Wi-Fi password is stored in the ESP32's flash in plain text, as with most hobby firmware.

Your camera is a **GC2145** (RGB565 -> JPEG in software); that is the default in `config.h`
(`CAMERA_SENSOR_RGB565 1`). Set it to `0` for a normal OV2640 board.

## 5. Use it
* **Live view:** the dashboard shows the camera live (about 2-5 frames per second - the GC2145 sensor needs software JPEG conversion).
  Frames go **directly from the camera to your browser**; nothing is sent to or saved on the server.
  The browser must be on the same Wi-Fi as the camera. Use *Pause live* if the Wi-Fi is busy.
* **Capture & analyse** (dashboard button) or the physical button: the camera takes one full-quality photo, the server saves it in `captures/` and runs the AI. Live view pauses during this and resumes when the result appears.
* Scan with the button on GPIO13, **or** the dashboard's **Capture & analyse**, **or** set `AUTO_CAPTURE_INTERVAL_SEC` in `config.h`.
* LEDs: **green** = healthy, **red** = disease, **both blink** = uncertain / error.
* Dashboard: `http://127.0.0.1:5000` (phone on same Wi-Fi: `http://<computer ip>:5000`). Shows photo, plant, disease, confidence,
  top-3 guesses, care tips and history. *Test with a photo* lets you try the model without the camera.
* Terminal prints one line per scan, e.g. `[14:02:11] DISEASE Tomato - Early blight (93.4%)`.

## Works on any Windows version, Linux and macOS
The project code is plain Python and does not depend on a Windows version. Use the launcher instead of the `.bat` files
(it works the same everywhere and always uses the venv you activated):
```
python leafguard.py check      # verifies Python version and packages
python leafguard.py server     # start server (shows the IP)
python leafguard.py prepare    # then: python leafguard.py train   (or: python leafguard.py all)
```
**Real requirements come from Python / TensorFlow, not from this project:**
* 64-bit OS and 64-bit Python 3.10-3.12.
* Windows 10/11 (64-bit) is the safe choice. Windows 7/8 cannot run current Python 3.10+ / TensorFlow.
* Windows also needs the *Microsoft Visual C++ Redistributable 2015-2022 (x64)*, and the CPU must support AVX (most PCs since ~2012).
* Linux (64-bit) and macOS (Intel or Apple Silicon) work with `pip install -r requirements.txt`.
* Old or weak PC: train on a stronger PC (or Google Colab), then copy `models/leafguard_model.keras` and `models/classes.json` to the old PC - running the server only needs the model, not the dataset.

## Folder map
| Path | What |
|---|---|
| `server/app.py` | Flask API + dashboard + IP banner (`/predict`, `/api/state`, `/api/capture`) |
| `training/` | `prepare_dataset.py`, `train_model.py`, `download_dataset.py`, `classes_plan.csv` |
| `firmware/LeafGuardCam/` | final ESP32-CAM sketch, `config.h`, `portal.h` (Wi-Fi setup hotspot + page) |
| `firmware/CameraCheck/` | your old `roki_camera` hardware test (optional) |
| `leafguard.py` | cross-platform launcher (check / ip / server / prepare / train / all) |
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
* Hardware (ESP32 sketch, setup hotspot, wiring, GC2145 on your board) could not be tested here - the portal code was only compile-checked against stubs and its page script syntax-checked; the server, training and the capture/trigger path were tested with a simulated camera.

## Troubleshooting
| Symptom | Fix |
|---|---|
| Serial: `Server reachable: NO` | Wrong computer IP (redo setup: hold button 3 s at power-up), different Wi-Fi, or firewall blocks port 5000 |
| Camera init failed / resets | Use stable 5V 2A, reseat ribbon, unplug red LED (GPIO15) |
| `EV-EOF-OVF` errors | In `LeafGuardCam.ino` change `FRAMESIZE_VGA` to `FRAMESIZE_CIF` |
| Dashboard says *Camera not connected* | ESP32 has not reached the server yet (check Serial Monitor) |
| *Capture & analyse* fails | PC cannot reach the ESP32 IP on port 80 - same network / no client isolation |
