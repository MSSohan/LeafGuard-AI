// LeafGuard AI - Wi-Fi setup portal (hotspot + captive page). Included once by LeafGuardCam.ino.
#pragma once
#include <WiFi.h>
#include <WebServer.h>
#include <DNSServer.h>
#include <Preferences.h>
#include <HTTPClient.h>
#include "config.h"

WebServer web(80);
Preferences prefs;
DNSServer dns;

String g_ssid, g_pass, g_sip;      // active settings (saved ones, else config.h defaults)
int g_sport = SERVER_PORT;

// ------------------------------------------------------------------ saved settings
// Accepts "192.168.1.5", "http://192.168.1.5:5000/" etc. and returns just the host part.
static String cleanHost(String h) {
  h.trim();
  if (h.startsWith("http://")) h = h.substring(7);
  else if (h.startsWith("https://")) h = h.substring(8);
  int sl = h.indexOf('/');
  if (sl >= 0) h = h.substring(0, sl);
  int co = h.indexOf(':');
  if (co >= 0) h = h.substring(0, co);
  h.trim();
  return h;
}

void loadCreds() {
  prefs.begin("leafguard", false);
  g_ssid = prefs.getString("ssid", "");
  g_pass = prefs.getString("pass", "");
  g_sip  = prefs.getString("sip", "");
  g_sport = prefs.getUShort("sport", 0);
  // If SERVER_IP in config.h was edited since the last upload, that edit wins over the value saved earlier.
  String cfgSeen = prefs.getString("cfgsip", "");
  if (strcmp(cfgSeen.c_str(), SERVER_IP) != 0) {
    g_sip = "";
    prefs.putString("sip", "");
    prefs.putString("cfgsip", SERVER_IP);
  }
  prefs.end();
  if (g_ssid.length() == 0 && strcmp(WIFI_SSID, "YOUR_WIFI_NAME") != 0) { g_ssid = WIFI_SSID; g_pass = WIFI_PASSWORD; }
  if (g_sip.length() == 0) g_sip = SERVER_IP;
  g_sip = cleanHost(g_sip);
  if (g_sport <= 0) g_sport = SERVER_PORT;
}

void saveCreds(const String& s, const String& p, const String& ip, int port) {
  prefs.begin("leafguard", false);
  prefs.putString("ssid", s);
  prefs.putString("pass", p);
  prefs.putString("sip", ip);
  prefs.putUShort("sport", (uint16_t)port);
  prefs.end();
}

void clearCreds() {
  prefs.begin("leafguard", false);
  prefs.clear();
  prefs.end();
  g_ssid = ""; g_pass = "";
}

// ------------------------------------------------------------------ portal page (no internet needed)
static const char PORTAL_HTML[] PROGMEM = R"rawliteral(<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>LeafGuard Wi-Fi Setup</title>
<style>
:root{--bg:#eef5f0;--card:#fff;--ink:#17301f;--mute:#62786a;--line:#dbe7de;--g:#1b7a3d;--r:#c5392f}
@media(prefers-color-scheme:dark){:root{--bg:#0f1913;--card:#17261d;--ink:#e7f2ea;--mute:#9bb2a3;--line:#2a3f31;--g:#3dbb6a;--r:#ee6c61}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.4 system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif}
.w{max-width:460px;margin:0 auto;padding:18px 14px 40px}h1{font-size:1.45rem;margin:6px 0 2px}
.sub{color:var(--mute);font-size:.92rem;margin-bottom:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;margin-bottom:14px}
.step{display:flex;align-items:center;gap:10px;font-weight:700;margin-bottom:10px}
.step i{width:26px;height:26px;border-radius:50%;background:var(--g);color:#fff;font-style:normal;display:flex;align-items:center;justify-content:center;font-size:.85rem;flex:none}
.step span{flex:1}
.net{display:flex;align-items:center;justify-content:space-between;width:100%;text-align:left;background:transparent;color:var(--ink);border:1px solid var(--line);border-radius:12px;padding:12px;margin-bottom:8px;font:inherit;cursor:pointer}
.net.sel{border-color:var(--g);box-shadow:0 0 0 2px var(--g) inset}.net small{color:var(--mute);letter-spacing:1px}
input{width:100%;font:inherit;padding:12px;border-radius:12px;border:1px solid var(--line);background:var(--bg);color:var(--ink)}
label{display:block;font-size:.85rem;color:var(--mute);margin:12px 0 4px}.row{display:flex;gap:8px}.row input{flex:1}
button.p{width:100%;padding:14px;border:0;border-radius:14px;background:var(--g);color:#fff;font:inherit;font-weight:700;font-size:1.05rem;cursor:pointer}
button.s{padding:0 14px;border:1px solid var(--line);border-radius:12px;background:transparent;color:var(--ink);font:inherit;cursor:pointer;white-space:nowrap}
.hint{color:var(--mute);font-size:.88rem;padding:6px 2px}.err{color:var(--r);font-weight:600}.ok{color:var(--g);font-weight:600}
.spin{width:40px;height:40px;border:4px solid var(--line);border-top-color:var(--g);border-radius:50%;animation:s 1s linear infinite;margin:12px auto}
@keyframes s{to{transform:rotate(360deg)}}.c{text-align:center}.big{font-size:2.4rem}.hide{display:none}
</style></head><body><div class="w">
<h1>&#127807; LeafGuard AI</h1><div class="sub">Camera Wi-Fi setup &middot; takes about 30 seconds</div>

<div id="main">
 <div class="card">
  <div class="step"><i>1</i><span>Choose your Wi-Fi</span><button class="s" id="rf" type="button">Refresh</button></div>
  <div id="list"><div class="hint">Scanning for networks...</div></div>
  <label for="ssid">Wi-Fi name (tap one above, or type it if hidden)</label>
  <input id="ssid" autocomplete="off" autocapitalize="none" spellcheck="false" maxlength="32" placeholder="Wi-Fi name">
  <div class="hint">Only 2.4 GHz networks work with ESP32.</div>
 </div>
 <div class="card">
  <div class="step"><i>2</i><span>Wi-Fi password</span></div>
  <div class="row"><input id="pass" type="password" autocomplete="off" autocapitalize="none" spellcheck="false" maxlength="63" placeholder="Password">
  <button class="s" id="eye" type="button">Show</button></div>
  <div class="hint" id="phint">Leave empty for an open network.</div>
 </div>
 <div class="card">
  <div class="step"><i>3</i><span>Computer IP (AI server)</span></div>
  <div class="row"><input id="sip" inputmode="decimal" autocomplete="off" placeholder="e.g. 192.168.1.23"><input id="sport" inputmode="numeric" style="max-width:90px" placeholder="5000"></div>
  <div class="hint">Shown in the terminal when you start the LeafGuard server. Both must be on the same Wi-Fi.</div>
 </div>
 <div class="err" id="msg"></div>
 <button class="p" id="go" type="button">Connect</button>
</div>

<div id="busy" class="card c hide"><div class="spin"></div><b>Connecting to <span id="bn"></span>...</b><div class="hint">This can take up to 20 seconds.</div></div>

<div id="done" class="card c hide"><div class="big">&#9989;</div><h2 style="margin:4px 0">Camera is online</h2>
 <div id="dtxt" class="hint"></div>
 <div class="hint">The camera restarts in a few seconds. Then reconnect your phone to your normal Wi-Fi.</div></div>

<div id="lost" class="card c hide"><div class="big">&#128246;</div><h2 style="margin:4px 0">Setup hotspot closed</h2>
 <div class="hint">This usually means the camera joined your Wi-Fi successfully (it switched channel, so your phone lost it).<br>
 Reconnect your phone to your normal Wi-Fi. A short green blink and the Serial Monitor confirm the connection. If the setup hotspot appears again, the password was wrong - just repeat setup.</div></div>

<div id="fail" class="card c hide"><div class="big">&#10060;</div><h2 style="margin:4px 0">Could not connect</h2>
 <div class="hint">Check the Wi-Fi name and password (use Show to look at it), and that the router is 2.4 GHz.</div>
 <button class="p" id="again" type="button" style="margin-top:12px">Try again</button></div>
</div>
<script>
const $=id=>document.getElementById(id);const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let secure=null;
function show(id){['main','busy','done','lost','fail'].forEach(x=>$(x).classList.toggle('hide',x!==id));window.scrollTo(0,0);}
function render(list){
  const box=$('list');box.textContent='';
  if(!list.length){const d=document.createElement('div');d.className='hint';d.textContent='No networks found. Type the name below or tap Refresh.';box.appendChild(d);return;}
  list.forEach(n=>{
    const b=document.createElement('button');b.type='button';b.className='net';
    const l=document.createElement('span');l.textContent=(n.secure?'\uD83D\uDD12 ':'\uD83D\uDD13 ')+n.ssid;
    const q=n.rssi>-55?4:n.rssi>-65?3:n.rssi>-75?2:1;
    const s=document.createElement('small');s.textContent='\u2582\u2584\u2586\u2588'.slice(0,q);
    b.appendChild(l);b.appendChild(s);
    b.onclick=()=>{document.querySelectorAll('.net').forEach(x=>x.classList.remove('sel'));b.classList.add('sel');
      $('ssid').value=n.ssid;secure=n.secure;
      $('phint').textContent=n.secure?'Enter the password for this network.':'Open network - no password needed.';
      if(n.secure)$('pass').focus();};
    box.appendChild(b);
  });
}
async function scan(){
  $('list').innerHTML='<div class="hint">Scanning for networks...</div>';
  for(let i=0;i<12;i++){
    try{const j=await(await fetch('/scan')).json();if(!j.scanning){render(j.networks);return;}}catch(e){}
    await sleep(1500);
  }
  render([]);
}
$('rf').onclick=scan;
$('eye').onclick=()=>{const p=$('pass');const h=p.type==='password';p.type=h?'text':'password';$('eye').textContent=h?'Hide':'Show';p.focus();};
$('ssid').oninput=()=>{secure=null;document.querySelectorAll('.net').forEach(x=>x.classList.remove('sel'));};
$('again').onclick=()=>{show('main');scan();};
$('go').onclick=async()=>{
  const ssid=$('ssid').value.trim();$('msg').textContent='';
  if(!ssid){$('msg').textContent='Please choose or type your Wi-Fi name.';return;}
  if(secure===true&&$('pass').value.length===0){$('msg').textContent='This network needs a password.';$('pass').focus();return;}
  const sip=$('sip').value.trim().replace(/^https?:\/\//i,'').split('/')[0].split(':')[0];
  $('sip').value=sip;
  if(sip&&!/^[A-Za-z0-9.\-]+$/.test(sip)){$('msg').textContent='Computer IP looks wrong. Example: 192.168.1.23';return;}
  $('bn').textContent=ssid;show('busy');
  const body=new URLSearchParams({ssid:ssid,pass:$('pass').value,sip:sip,sport:$('sport').value||'5000'});
  try{const r=await fetch('/connect',{method:'POST',body:body});const j=await r.json();
    if(!j.ok){show('main');$('msg').textContent=j.error||'Could not start connection.';return;}}
  catch(e){show('lost');return;}
  let errs=0;
  for(;;){
    await sleep(1500);
    try{
      const j=await(await fetch('/status')).json();errs=0;
      if(j.state==='ok'){
        let t='Joined "'+j.ssid+'" - camera IP '+j.ip+'.<br>';
        t+=j.server==='ok'?'<span class="ok">AI server found.</span>':
           j.server==='skipped'?'AI server IP not set.':
           '<span class="err">Could not reach the AI server.</span> Check the computer IP and that the server is running (allow Python in the firewall). To change it later: hold the camera button for 3 s while powering on.';
        $('dtxt').innerHTML=t;show('done');return;}
      if(j.state==='failed'){show('fail');return;}
    }catch(e){errs++;if(errs>=3){show('lost');return;}}
  }
};
(async()=>{
  try{const i=await(await fetch('/info')).json();
    if(i.sip)$('sip').value=i.sip;if(i.sport)$('sport').value=i.sport;
    if(i.saved){$('ssid').value=i.saved;}}catch(e){}
  scan();
})();
</script></body></html>)rawliteral";

// ------------------------------------------------------------------ portal logic
enum PState { P_IDLE, P_CONNECTING, P_OK, P_FAIL };
static PState pState = P_IDLE;
static String pSsid, pPass, pSip, pIp, pServerStat = "unknown", apName;
static int pPort = 5000;
static unsigned long pStart = 0, restartAt = 0;

static String jsonEsc(const String& s) {
  String o;
  for (size_t i = 0; i < s.length(); i++) {
    char c = s[i];
    if (c == '"' || c == '\\') { o += '\\'; o += c; }
    else if ((uint8_t)c < 0x20) o += ' ';
    else o += c;
  }
  return o;
}

static String scanJson() {
  int n = WiFi.scanComplete();
  if (n == WIFI_SCAN_RUNNING) return "{\"scanning\":true,\"networks\":[]}";
  if (n < 0) { WiFi.scanNetworks(true); return "{\"scanning\":true,\"networks\":[]}"; }
  int cnt = n > 30 ? 30 : n;
  bool used[30];
  for (int i = 0; i < 30; i++) used[i] = false;
  String out = "{\"scanning\":false,\"networks\":[";
  String seen = "|";
  bool first = true;
  for (int k = 0; k < cnt; k++) {
    int best = -1;
    for (int i = 0; i < cnt; i++) if (!used[i] && (best < 0 || WiFi.RSSI(i) > WiFi.RSSI(best))) best = i;
    if (best < 0) break;
    used[best] = true;
    String s = WiFi.SSID(best);
    if (s.length() == 0) continue;                       // hidden network
    String key = "|" + s + "|";
    if (seen.indexOf(key) >= 0) continue;                // keep strongest of duplicates
    seen += s + "|";
    if (!first) out += ",";
    first = false;
    out += "{\"ssid\":\"" + jsonEsc(s) + "\",\"rssi\":" + String(WiFi.RSSI(best)) +
           ",\"secure\":" + (WiFi.encryptionType(best) != WIFI_AUTH_OPEN ? "true" : "false") + "}";
  }
  out += "]}";
  WiFi.scanDelete();
  return out;
}

static bool testServer(const String& ip, int port) {
  if (ip.length() == 0) return false;
  HTTPClient http;
  http.begin("http://" + ip + ":" + String(port) + "/api/health");
  http.setConnectTimeout(2500);
  http.setTimeout(2500);
  int code = http.GET();
  http.end();
  return code == 200;
}

static void handleRoot()   { web.sendHeader("Cache-Control", "no-store"); web.send_P(200, "text/html", PORTAL_HTML); }
static void handleScan()   { web.send(200, "application/json", scanJson()); }
static void handleInfo() {
  String j = "{\"ap\":\"" + jsonEsc(apName) + "\",\"sip\":\"" + jsonEsc(g_sip) + "\",\"sport\":" + String(g_sport) +
             ",\"saved\":\"" + jsonEsc(g_ssid) + "\"}";
  web.send(200, "application/json", j);
}
static void handleRedirect() {
  web.sendHeader("Location", String("http://") + WiFi.softAPIP().toString() + "/", true);
  web.send(302, "text/plain", "");
}
static void handleConnect() {
  String ssid = web.arg("ssid"), pass = web.arg("pass");
  if (ssid.length() == 0 || ssid.length() > 32) { web.send(400, "application/json", "{\"ok\":false,\"error\":\"Please enter your Wi-Fi name.\"}"); return; }
  if (pass.length() > 63) { web.send(400, "application/json", "{\"ok\":false,\"error\":\"Password is too long.\"}"); return; }
  pSsid = ssid; pPass = pass;
  pSip = cleanHost(web.arg("sip"));
  if (pSip.length() == 0) pSip = g_sip;
  pPort = web.arg("sport").toInt();
  if (pPort <= 0 || pPort > 65535) pPort = 5000;
  pIp = ""; pServerStat = "unknown";
  WiFi.disconnect(false);
  WiFi.begin(pSsid.c_str(), pPass.c_str());
  pState = P_CONNECTING; pStart = millis();
  web.send(200, "application/json", "{\"ok\":true}");
}
static void handleStatus() {
  const char* st = pState == P_IDLE ? "idle" : pState == P_CONNECTING ? "connecting" : pState == P_OK ? "ok" : "failed";
  String j = String("{\"state\":\"") + st + "\",\"ip\":\"" + pIp + "\",\"server\":\"" + pServerStat +
             "\",\"ssid\":\"" + jsonEsc(pSsid) + "\"}";
  web.send(200, "application/json", j);
}

// Opens the hotspot + setup page. Never returns (restarts the ESP32 once Wi-Fi is configured).
void runPortal() {
  bool hasSaved = g_ssid.length() > 0;
  WiFi.disconnect(true);
  delay(100);
  WiFi.mode(WIFI_AP_STA);
  uint64_t mac = ESP.getEfuseMac();
  char nm[48];
  snprintf(nm, sizeof(nm), "%s-%04X", AP_NAME_PREFIX, (unsigned)((mac >> 32) & 0xFFFF));
  apName = nm;
  if (strlen(AP_PASSWORD) >= 8) WiFi.softAP(nm, AP_PASSWORD); else WiFi.softAP(nm);
  delay(300);
  dns.start(53, "*", WiFi.softAPIP());
  web.on("/", handleRoot);
  web.on("/scan", handleScan);
  web.on("/info", handleInfo);
  web.on("/connect", HTTP_POST, handleConnect);
  web.on("/status", handleStatus);
  web.onNotFound(handleRedirect);              // makes phones open the page automatically (captive portal)
  web.begin();
  Serial.println("\n*** Wi-Fi SETUP MODE ***");
  Serial.println("1) On your phone, connect to Wi-Fi: " + apName + (strlen(AP_PASSWORD) >= 8 ? String("  (password: ") + AP_PASSWORD + ")" : String("  (no password)")));
  Serial.println("2) The setup page opens by itself, or browse to http://" + WiFi.softAPIP().toString());
  Serial.println("LEDs alternate red/green while in setup mode.");

  unsigned long lastRetry = millis();
  for (;;) {
    dns.processNextRequest();
    web.handleClient();
    if (pState == P_OK) { digitalWrite(LED_GREEN, HIGH); digitalWrite(LED_RED, LOW); }
    else { bool ph = (millis() / 500) % 2; digitalWrite(LED_GREEN, ph); digitalWrite(LED_RED, !ph); }

    if (pState == P_CONNECTING) {
      if (WiFi.status() == WL_CONNECTED) {
        pIp = WiFi.localIP().toString();
        saveCreds(pSsid, pPass, pSip, pPort);
        g_ssid = pSsid; g_pass = pPass; g_sip = pSip; g_sport = pPort;
        pServerStat = pSip.length() == 0 ? "skipped" : (testServer(pSip, pPort) ? "ok" : "fail");
        pState = P_OK; restartAt = millis() + 10000;
        Serial.println("Wi-Fi saved. Camera IP: " + pIp + "  server test: " + pServerStat);
      } else if (millis() - pStart > 20000) {
        WiFi.disconnect(false);
        pState = P_FAIL;
        Serial.println("Connection failed - wrong password or weak signal.");
      }
    }
    if (pState == P_OK && millis() > restartAt) { Serial.println("Restarting..."); delay(200); ESP.restart(); }

    // Router was just offline? If nobody is using the hotspot, quietly retry the saved Wi-Fi.
    if (hasSaved && pState != P_CONNECTING && pState != P_OK && WiFi.softAPgetStationNum() == 0 && millis() - lastRetry > 30000) {
      lastRetry = millis();
      WiFi.begin(g_ssid.c_str(), g_pass.c_str());
      unsigned long t = millis();
      while (WiFi.status() != WL_CONNECTED && millis() - t < 10000) { dns.processNextRequest(); web.handleClient(); delay(100); }
      if (WiFi.status() == WL_CONNECTED) { Serial.println("Saved Wi-Fi is back - restarting."); delay(200); ESP.restart(); }
      WiFi.disconnect(false);
    }
    delay(2);
  }
}
