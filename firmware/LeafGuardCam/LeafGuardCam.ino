/*
  LeafGuard AI - ESP32-CAM node  (AI Thinker board)
  - Press the button (or click "Capture now" on the dashboard) -> photo is taken, sent to the AI server,
    and the result lights the LEDs:  GREEN = healthy | RED = disease | both blink = uncertain / error
  - Serial Monitor (115200) shows the ESP32 IP, server reachability and the full AI result.

  Arduino IDE:  Board "AI Thinker ESP32-CAM", Partition "Huge APP" (optional), PSRAM Enabled.
  First start: the camera opens a "LeafGuard-Setup-XXXX" hotspot - connect with your phone and enter Wi-Fi + computer IP
  on the page that appears (or pre-fill config.h). Hold the button 3 s at power-up to erase saved Wi-Fi.
*/
#include "config.h"
#include "esp_camera.h"
#include "img_converters.h"
#include "soc/soc.h"            // brownout handling
#include "soc/rtc_cntl_reg.h"
#include <WiFi.h>
#include <HTTPClient.h>
#include <WebServer.h>
#include "portal.h"        // Wi-Fi setup hotspot + saved settings (defines `web`, g_ssid, g_pass, g_sip, g_sport)

// ---- AI Thinker ESP32-CAM pin map ----
#define PWDN_GPIO_NUM     32
#define RESET_GPIO_NUM    -1
#define XCLK_GPIO_NUM      0
#define SIOD_GPIO_NUM     26
#define SIOC_GPIO_NUM     27
#define Y9_GPIO_NUM       35
#define Y8_GPIO_NUM       34
#define Y7_GPIO_NUM       39
#define Y6_GPIO_NUM       36
#define Y5_GPIO_NUM       21
#define Y4_GPIO_NUM       19
#define Y3_GPIO_NUM       18
#define Y2_GPIO_NUM        5
#define VSYNC_GPIO_NUM    25
#define HREF_GPIO_NUM     23
#define PCLK_GPIO_NUM     22

volatile bool captureRequested = false;
unsigned long ledOffAt = 0;              // result LED switches off by itself (non-blocking)
bool buttonWasPressed = false;
unsigned long lastCaptureMs = 0, lastHeartbeatMs = 0, lastAutoMs = 0, lastWifiCheckMs = 0;
const unsigned long DEBOUNCE_MS = 250;

String serverBase() { return String("http://") + g_sip + ":" + String(g_sport); }

void ledsOff() { digitalWrite(LED_GREEN, LOW); digitalWrite(LED_RED, LOW); }
void blinkBoth(int n) { for (int i = 0; i < n; i++) { digitalWrite(LED_GREEN, HIGH); digitalWrite(LED_RED, HIGH); delay(200); ledsOff(); delay(200); } }
void flashError()     { digitalWrite(LED_RED, HIGH); delay(800); ledsOff(); }

bool connectWiFi(unsigned long timeoutMs) {
  if (WiFi.status() == WL_CONNECTED) return true;
  if (g_ssid.length() == 0) return false;
  WiFi.mode(WIFI_STA);
  WiFi.begin(g_ssid.c_str(), g_pass.c_str());
  Serial.print("Connecting to Wi-Fi");
  unsigned long t0 = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < timeoutMs) { delay(500); Serial.print("."); }
  Serial.println();
  return WiFi.status() == WL_CONNECTED;
}

bool initCamera() {
  camera_config_t c;
  c.ledc_channel = LEDC_CHANNEL_0;  c.ledc_timer = LEDC_TIMER_0;
  c.pin_d0 = Y2_GPIO_NUM; c.pin_d1 = Y3_GPIO_NUM; c.pin_d2 = Y4_GPIO_NUM; c.pin_d3 = Y5_GPIO_NUM;
  c.pin_d4 = Y6_GPIO_NUM; c.pin_d5 = Y7_GPIO_NUM; c.pin_d6 = Y8_GPIO_NUM; c.pin_d7 = Y9_GPIO_NUM;
  c.pin_xclk = XCLK_GPIO_NUM; c.pin_pclk = PCLK_GPIO_NUM; c.pin_vsync = VSYNC_GPIO_NUM; c.pin_href = HREF_GPIO_NUM;
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
  c.pin_sccb_sda = SIOD_GPIO_NUM; c.pin_sccb_scl = SIOC_GPIO_NUM;      // ESP32 core 3.x
#else
  c.pin_sscb_sda = SIOD_GPIO_NUM; c.pin_sscb_scl = SIOC_GPIO_NUM;      // ESP32 core 2.x
#endif
  c.pin_pwdn = PWDN_GPIO_NUM; c.pin_reset = RESET_GPIO_NUM;
  c.grab_mode = CAMERA_GRAB_LATEST;
  c.jpeg_quality = 12;
  c.fb_count = 1;
#if CAMERA_SENSOR_RGB565
  c.pixel_format = PIXFORMAT_RGB565;       // GC2145: raw frame, converted to JPEG with frame2jpg()
  c.xclk_freq_hz = 10000000;               // 10 MHz avoids cam_hal EV-EOF-OVF errors
#else
  c.pixel_format = PIXFORMAT_JPEG;         // OV2640: hardware JPEG
  c.xclk_freq_hz = 20000000;
#endif
  if (psramFound()) {
    Serial.println("PSRAM found");
    c.frame_size = FRAMESIZE_VGA;          // 640x480. If EV-EOF-OVF appears use FRAMESIZE_CIF
    c.fb_location = CAMERA_FB_IN_PSRAM;
  } else {
    Serial.println("PSRAM NOT found - using small frames");
    c.frame_size = FRAMESIZE_QVGA;
    c.fb_location = CAMERA_FB_IN_DRAM;
  }
  esp_err_t err = esp_camera_init(&c);
  if (err != ESP_OK) { Serial.printf("Camera init failed: 0x%x\n", err); return false; }
  sensor_t* s = esp_camera_sensor_get();
  if (s) Serial.printf("Sensor PID: 0x%x (GC2145 = 0x2145, OV2640 = 0x26)\n", s->id.PID);
  return true;
}

void setFrameSize(framesize_t fs) {
  sensor_t* s = esp_camera_sensor_get();
  if (!s) return;
  s->set_framesize(s, fs);
  for (int i = 0; i < 2; i++) { camera_fb_t* t = esp_camera_fb_get(); if (t) esp_camera_fb_return(t); }
}

// Take a photo and return it as a malloc'd JPEG buffer (caller must free()).
bool captureJpeg(uint8_t** out, size_t* len) {
  for (int i = 0; i < WARMUP_FRAMES; i++) {
    camera_fb_t* t = esp_camera_fb_get();
    if (t) esp_camera_fb_return(t);
  }
  camera_fb_t* fb = esp_camera_fb_get();
  if (!fb) return false;
  bool ok = false;
  if (fb->format == PIXFORMAT_JPEG) {
    *out = (uint8_t*)malloc(fb->len);
    if (*out) { memcpy(*out, fb->buf, fb->len); *len = fb->len; ok = true; }
  } else {
    ok = frame2jpg(fb, JPEG_SEND_QUALITY, out, len) && *out && *len > 0;
  }
  esp_camera_fb_return(fb);
  return ok;
}

// Compact the JSON (drop spaces) so simple indexOf() checks are reliable.
void showResult(int code, String body) {
  body.replace(" ", "");
  if (code == 200 && body.indexOf("\"status\":\"healthy\"") >= 0) {
    Serial.println(">>> HEALTHY leaf");
    digitalWrite(LED_GREEN, HIGH); ledOffAt = millis() + 3000;
  } else if (code == 200 && body.indexOf("\"status\":\"disease\"") >= 0) {
    Serial.println(">>> DISEASE detected");
    digitalWrite(LED_RED, HIGH); ledOffAt = millis() + 3000;
  } else {
    Serial.println(">>> Uncertain / error - retake the photo");
    blinkBoth(3);
  }
}

void captureAndSend() {
  Serial.println("\nCapturing leaf image...");
  ledsOff();
  uint8_t* jpg = NULL; size_t jlen = 0;
  setFrameSize(CAPTURE_FRAMESIZE);   
  bool got = captureJpeg(&jpg, &jlen);   
  setFrameSize(LIVE_FRAMESIZE);   
  if (!got) { Serial.println("Capture / JPEG conversion failed"); flashError(); return; }
  Serial.printf("JPEG size: %u bytes\n", (unsigned)jlen);

  if (!connectWiFi(10000)) { Serial.println("Wi-Fi not connected"); free(jpg); flashError(); return; }

  HTTPClient http;
  http.begin(serverBase() + "/predict");
  http.addHeader("Content-Type", "image/jpeg");
  http.addHeader("X-Device", "leafguard-cam");
  http.setConnectTimeout(5000);
  http.setTimeout(30000);
  int code = http.POST(jpg, jlen);
  String body = (code > 0) ? http.getString() : http.errorToString(code);
  http.end();
  free(jpg);
  Serial.printf("Server HTTP code: %d\n", code);
  Serial.println(body);
  if (code <= 0) Serial.println("Cannot reach server. Check the computer IP (hold the button 3 s at power-up to redo Wi-Fi setup), same Wi-Fi, and PC firewall (allow port 5000).");
  showResult(code, body);
  lastCaptureMs = millis();
}

void heartbeat() {          // tells the dashboard the camera is online
  if (WiFi.status() != WL_CONNECTED) return;
  HTTPClient http;
  http.begin(serverBase() + "/api/hello");
  http.addHeader("X-Device", "leafguard-cam");
  http.setConnectTimeout(1500);
  http.setTimeout(2000);
  http.GET();
  http.end();
}

// ---- Live view: one JPEG frame per request, straight to the browser. Nothing is sent to or stored on the server. ----
void handleLive() {
  camera_fb_t* fb = esp_camera_fb_get();
  if (!fb) { web.send(503, "text/plain", "camera busy"); return; }
  uint8_t* jpg = NULL; size_t len = 0;
  bool own = false;                                   // true = jpg was malloc'd by frame2jpg and must be freed
  if (fb->format == PIXFORMAT_JPEG) { jpg = fb->buf; len = fb->len; }
  else {
    own = frame2jpg(fb, LIVE_JPEG_QUALITY, &jpg, &len);
    esp_camera_fb_return(fb); fb = NULL;
    if (!own || !jpg || len == 0) { web.send(500, "text/plain", "jpeg failed"); return; }
  }
  web.sendHeader("Cache-Control", "no-store");
  web.sendHeader("Access-Control-Allow-Origin", "*");
  web.setContentLength(len);
  web.send(200, "image/jpeg", "");
  web.sendContent((const char*)jpg, len);
  if (own) free(jpg);
  if (fb) esp_camera_fb_return(fb);
}

void setup() {
  WRITE_PERI_REG(RTC_CNTL_BROWN_OUT_REG, 0);      // remove this line if you prefer brownout resets
  Serial.begin(115200);
  pinMode(BUTTON_PIN, INPUT_PULLUP);
  pinMode(LED_GREEN, OUTPUT); pinMode(LED_RED, OUTPUT);
  ledsOff();
  delay(1000);
  Serial.println("\n=== LeafGuard AI camera node ===");

  // ---- Wi-Fi: saved settings -> connect; otherwise open the setup hotspot ----
  loadCreds();
  if (digitalRead(BUTTON_PIN) == LOW) {              // hold button 3 s at power-up = forget Wi-Fi
    Serial.println("Button held - keep holding 3 s to erase saved Wi-Fi...");
    unsigned long t = millis();
    while (digitalRead(BUTTON_PIN) == LOW && millis() - t < 3000) delay(20);
    if (digitalRead(BUTTON_PIN) == LOW) { clearCreds(); blinkBoth(3); Serial.println("Saved Wi-Fi erased."); }
  }
  if (!connectWiFi(WIFI_CONNECT_TIMEOUT_MS)) {
    Serial.println(g_ssid.length() ? "Could not join saved Wi-Fi." : "No Wi-Fi saved yet.");
    runPortal();                                      // never returns
  }
  Serial.print("Connected to \"" + g_ssid + "\". ESP32 IP: "); Serial.println(WiFi.localIP());
  WiFi.setSleep(false);                              // no Wi-Fi power saving -> smoother live view

  if (!initCamera()) {
     setFrameSize(LIVE_FRAMESIZE);
    Serial.println("Camera failed. Check the ribbon cable and power (5V 2A).");
    while (true) { digitalWrite(LED_RED, !digitalRead(LED_RED)); delay(300); }
  }

  web.on("/", []() { web.send(200, "text/plain", "LeafGuard camera node. /live.jpg = live frame, /capture = take a scan."); });
  web.on("/live.jpg", handleLive);
  web.on("/capture", []() { captureRequested = true; web.send(200, "text/plain", "capturing"); });
  web.begin();

  Serial.println("Server target: " + serverBase() + "/predict");
  if (WiFi.status() == WL_CONNECTED) {
    HTTPClient http;
    http.begin(serverBase() + "/api/health");
    http.setConnectTimeout(3000);
    http.setTimeout(3000);
    int code = http.GET();
    http.end();
    Serial.println(code == 200 ? "Server reachable: YES" : "Server reachable: NO - wrong computer IP (hold button 3 s at power-up to redo setup) or firewall");
    heartbeat();
  }
  Serial.println("Ready. Press the button to scan a leaf.");
  blinkBoth(1);
}

void loop() {
  web.handleClient();

  // keep Wi-Fi alive
  if (millis() - lastWifiCheckMs > 10000) {
    lastWifiCheckMs = millis();
    if (WiFi.status() != WL_CONNECTED) { Serial.println("Wi-Fi lost, reconnecting..."); WiFi.disconnect(); WiFi.begin(g_ssid.c_str(), g_pass.c_str()); }
  }
  // heartbeat every 30 s
  if (millis() - lastHeartbeatMs > 30000) { lastHeartbeatMs = millis(); heartbeat(); }

  // button
  bool pressed = (digitalRead(BUTTON_PIN) == LOW);
  if (pressed && !buttonWasPressed && millis() - lastCaptureMs > DEBOUNCE_MS) {
    buttonWasPressed = true;
    captureAndSend();
  }
  if (!pressed) buttonWasPressed = false;

  // dashboard trigger
  if (ledOffAt && millis() > ledOffAt) { ledsOff(); ledOffAt = 0; }
  if (captureRequested) { captureRequested = false; captureAndSend(); }

#if AUTO_CAPTURE_INTERVAL_SEC > 0
  if (millis() - lastAutoMs > (unsigned long)AUTO_CAPTURE_INTERVAL_SEC * 1000UL) { lastAutoMs = millis(); captureAndSend(); }
#endif
  delay(5);
}
