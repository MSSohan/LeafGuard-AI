// ===================== LeafGuard AI - ESP32-CAM settings =====================
// 1) Start the server on your PC:  python server/app.py
// 2) The terminal prints  ">>> COMPUTER IP : x.x.x.x"  -> paste it into SERVER_IP below.
//    (or run the server with --write-config and it fills SERVER_IP for you)

#define WIFI_SSID      "YOUR_WIFI_NAME"       // 2.4 GHz network (ESP32 does not support 5 GHz)
#define WIFI_PASSWORD  "YOUR_WIFI_PASSWORD"

#define SERVER_IP      "192.168.68.139"         // <-- IP shown in the server terminal
#define SERVER_PORT    5000

// Camera sensor: your boards used GC2145 (RGB565 -> JPEG in software).
//   1 = GC2145 (or any sensor without hardware JPEG)     0 = OV2640 (hardware JPEG)
#define CAMERA_SENSOR_RGB565   1

// Automatic scan every N seconds (0 = off, use button / dashboard only)
#define AUTO_CAPTURE_INTERVAL_SEC  0

// Image quality sent to the AI (1-100 for software JPEG). Higher = bigger upload.
#define LIVE_JPEG_QUALITY  40
#define LIVE_FRAMESIZE     FRAMESIZE_QVGA   // live view size (320x240, fast)
#define CAPTURE_FRAMESIZE  FRAMESIZE_VGA    // size of the photo sent to the AI (640x480)
// Live view on the dashboard (frames go camera -> browser only). Lower number = faster but blurrier.
#define LIVE_JPEG_QUALITY  50
// Frames thrown away before the real shot so exposure / white balance settle
#define WARMUP_FRAMES      2

// Pins (GPIO13/14/15 are the microSD pins - do not use an SD card with this build)
#define BUTTON_PIN  13      // push button: GPIO13 -> GND
#define LED_GREEN   14      // healthy
#define LED_RED     15      // disease  (GPIO15 is a boot-strap pin: if boot fails, unplug this LED)

// ---- Wi-Fi setup hotspot (captive portal) ----
// If the camera cannot join a saved Wi-Fi it creates its own hotspot "LeafGuard-Setup-XXXX".
// Connect your phone to it, a setup page opens (or browse to http://192.168.4.1), pick your Wi-Fi, type the password.
// Leave WIFI_SSID above as "YOUR_WIFI_NAME" to always use this setup page instead of hard-coding Wi-Fi.
#define AP_NAME_PREFIX   "LeafGuard-Setup"
#define AP_PASSWORD      ""        // "" = open hotspot (easiest). Or set 8+ characters to protect it.
#define WIFI_CONNECT_TIMEOUT_MS  20000
// To erase saved Wi-Fi: hold the button while powering on / pressing RESET for 3 seconds.
