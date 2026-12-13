#include <Arduino.h>
#include <ESPmDNS.h>
#include <NetworkClientSecure.h>
#include <Preferences.h>
#include <TFT_eSPI.h>
#include <Update.h>
#include <WiFi.h>
#include <atomic>

constexpr unsigned BUILD = 302;
constexpr char VERSION[] = "v0.3.2";
constexpr size_t PIXELS = 320 * 240;
TFT_eSPI lcd;
Preferences prefs;
static uint16_t palette[256], row[320];
uint8_t *frame;
String ssid, password, key, shown;
IPAddress host;
#include "touch.h"
Navigation nav;
Gesture gesture;
QueueHandle_t requests, results, accepted;
struct Result {
  Selection view;
  unsigned pages;
};
uint32_t lastFrame, nextPoll;
bool online = false, mdns = false, busy = false;
unsigned failures = 0;
std::atomic_bool updating{false};
bool immediate = false;
constexpr uint16_t mint = 0x77d4;
constexpr int Backlight = 21;

void footer() {
  lcd.fillRect(0, Footer, 320, 38, TFT_BLACK);
  lcd.drawFastHLine(0, Footer, 320, 0x2226);
  int active = nav.view.page > System ? nav.origin : nav.view.page;
  for (int i = 0; i < 3; i++) {
    if (active == i)
      lcd.fillRoundRect(70 * i + 20, 218, 30, 7, 3, mint);
    else
      lcd.fillCircle(70 * i + 35, 221, 4, 0x7410);
  }
  lcd.setTextSize(2);
  lcd.setTextColor(mint, TFT_BLACK);
  lcd.drawCentreString(VERSION, 264, 214, 1);
}
void status(const String &message) {
  if (shown == message)
    return;
  shown = message;
  online = false;
  lcd.fillScreen(TFT_BLACK);
  lcd.setTextSize(2);
  lcd.setTextColor(mint);
  lcd.drawCentreString("FORGE MINI", 160, 72, 1);
  lcd.setTextColor(TFT_WHITE);
  lcd.drawCentreString(message, 160, 112, 1);
  lcd.setTextSize(1);
  lcd.drawCentreString(String("Build ") + BUILD, 160, 155, 1);
  if (lastFrame)
    lcd.drawCentreString("Last screen unavailable", 160, 175, 1);
  footer();
}
void metrics() {
  if (!online || (nav.view.page != System && nav.view.page != Device))
    return;
  lcd.setTextColor(TFT_WHITE, TFT_BLACK);
  lcd.setTextSize(2);
  lcd.fillRect(148, 112, 172, 88, TFT_BLACK);
  String signal = WiFi.status() == WL_CONNECTED ? String(WiFi.RSSI()) + " dBm"
                                                : "Unavailable";
  lcd.drawRightString(signal, 308, 117, 1);
  lcd.drawRightString(String((millis() - lastFrame) / 1000) + " s", 308, 146,
                      1);
  lcd.drawRightString(String(VERSION) + " / " + BUILD, 308, 175, 1);
}
void displayFrame() {
  lcd.startWrite();
  lcd.setAddrWindow(0, 0, 320, Footer);
  for (int y = 0; y < Footer; y++) {
    for (int x = 0; x < 320; x++)
      row[x] = palette[frame[y * 320 + x]];
    lcd.pushColors(row, 320, true);
  }
  lcd.endWrite();
  lastFrame = millis();
  online = true;
  shown = "";
  footer();
  metrics();
}
String unhex(String h) {
  String r;
  if (h.length() % 2)
    return "";
  for (unsigned i = 0; i < h.length(); i += 2) {
    if (!isxdigit(h[i]) || !isxdigit(h[i + 1]))
      return "";
    r += (char)strtol(h.substring(i, i + 2).c_str(), nullptr, 16);
  }
  return r;
}
void provision() {
  String cmd = Serial.readStringUntil('\n');
  if (cmd == "WHO")
    Serial.printf("FORGE-%012llx\n", ESP.getEfuseMac());
  if (!cmd.startsWith("SET "))
    return;
  int a = cmd.indexOf(' ', 4), b = cmd.indexOf(' ', a + 1);
  if (a < 5 || b <= a)
    return;
  String s = unhex(cmd.substring(4, a)), p = unhex(cmd.substring(a + 1, b)),
         k = cmd.substring(b + 1);
  if (!s.length() || s.length() > 32 || p.length() < 8 || p.length() > 63 ||
      k.length() != 64)
    return;
  if (!prefs.putString("ssid", s) || !prefs.putString("password", p) ||
      !prefs.putString("key", k))
    return;
  Serial.println("SAVED");
  Serial.flush();
  delay(150);
  ESP.restart();
}
// A TLS record can end between any two pixels. Wait for the next record.
bool readFully(NetworkClientSecure &client, uint8_t *dest, size_t count) {
  uint32_t last = millis();
  while (count) {
    int n = client.available();
    if (n > 0) {
      int got = client.read(dest, min(count, (size_t)n));
      if (got > 0) {
        dest += got;
        count -= got;
        last = millis();
        continue;
      }
    }
    if (millis() - last > 8000 || !client.connected())
      return false;
    delay(2);
  }
  return true;
}
bool receiveFrame(Selection requested) {
  if (!mdns)
    mdns = MDNS.begin("forge-mini");
  if (!host || failures >= 3) {
    IPAddress discovered =
        mdns ? MDNS.queryHost("homestead-pi", 1800) : IPAddress();
    host = discovered;
#ifdef CORE_FALLBACK_IP
    if (!host)
      host.fromString(CORE_FALLBACK_IP);
#endif
  }
  if (!host)
    return false;
  NetworkClientSecure client;
  client.setPreSharedKey("forge-mini", key.c_str());
  client.setHandshakeTimeout(6);
  client.setTimeout(8000);
  if (!client.connect(host, 8766, 5000)) {
    Serial.println("ERROR TLS");
    return false;
  }
  client.printf("MINI %u %s %u%s\n", BUILD, names[requested.page],
                requested.offset, requested.scheduled ? " poll" : "");
  String header = client.readStringUntil('\n');
  if (requested.scheduled && header.startsWith("UPDATE ")) {
    size_t n = header.substring(7).toInt();
    if (!n || n > ESP.getFreeSketchSpace() || !Update.begin(n))
      return false;
    updating = true;
    while (n) {
      size_t chunk = min(n, (size_t)4096);
      if (!readFully(client, frame, chunk) ||
          Update.write(frame, chunk) != chunk) {
        Update.abort();
        return false;
      }
      n -= chunk;
    }
    if (!Update.end()) {
      Update.abort();
      return false;
    }
    client.print("OK\n");
    delay(500);
    ESP.restart();
  }
  unsigned offset = 0, pages = 0;
  if (sscanf(header.c_str(), "FRAME %u %u", &offset, &pages) != 2 || !pages ||
      pages > 100000 || offset >= pages)
    return false;
  if (!readFully(client, (uint8_t *)palette, sizeof palette) ||
      !readFully(client, frame, PIXELS)) {
    Serial.println("ERROR pixels");
    return false;
  }
  Selection confirmed = requested;
  confirmed.offset = offset;
  Result result{confirmed, pages};
  // UI owns the TFT. Hold the single buffer until the UI consumes or discards
  // it.
  xQueueSend(results, &result, portMAX_DELAY);
  bool used = false;
  xQueueReceive(accepted, &used, portMAX_DELAY);
  if (!used)
    return true;
  client.print("OK\n");
  delay(80);
  Serial.printf("FRAME %lu\n", millis());
  return true;
}

void worker(void *) {
  Selection request;
  while (true) {
    xQueueReceive(requests, &request, portMAX_DELAY);
    if (receiveFrame(request)) {
      failures = 0;
      continue;
    }
    updating = false;
    failures++;
    Result failed{request, 0};
    xQueueSend(results, &failed, portMAX_DELAY);
  }
}
void setup() {
  Serial.begin(115200);
  Serial.setTimeout(1000);
  lcd.init();
  lcd.setRotation(3);
  lcd.invertDisplay(false);
  if (ledcAttach(Backlight, 5000, 8))
    ledcWrite(Backlight, 255);
  else {
    pinMode(Backlight, OUTPUT);
    digitalWrite(Backlight, HIGH);
  }
  prefs.begin("forge", false);
  ssid = prefs.getString("ssid", "");
  password = prefs.getString("password", "");
  key = prefs.getString("key", "");
  beginTouch();
  status("Hold to calibrate");
  uint32_t boot = millis(), held = 0;
  Point raw{};
  while (millis() - boot < 3200) {
    if (Serial.available())
      provision();
    delay(12);
    if (!readTouch(raw)) {
      held = 0;
      continue;
    }
    if (!held)
      held = millis();
    if (millis() - held < 900)
      continue;
    while (digitalRead(TouchIRQ) == LOW && millis() - held < 5000)
      delay(15);
    bool ok = runCalibration();
    status(ok ? "Calibration saved" : "Calibration failed");
    delay(1600);
    break;
  }
  if (!key.length()) {
    status("USB setup");
    return;
  }
  status("Joining Wi-Fi");
  frame = (uint8_t *)malloc(PIXELS);
  requests = xQueueCreate(1, sizeof(Selection));
  results = xQueueCreate(1, sizeof(Result));
  accepted = xQueueCreate(1, sizeof(bool));
  WiFi.persistent(false);
  WiFi.setHostname("forge-mini");
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(ssid.c_str(), password.c_str());
  if (!frame || !requests || !results || !accepted ||
      xTaskCreate(worker, "mini-tls", 12288, nullptr, 1, nullptr) != pdPASS) {
    status("Memory error");
    delay(5000);
    ESP.restart();
  }
}

void loop() {
  delay(12);
  if (Serial.available())
    provision();
  if (!key.length())
    return;
  if (updating) {
    status("Updating firmware");
    return;
  }
  uint32_t now = millis();
  Selection before = nav.view;
  if (calibrated) {
    Point raw{};
    bool down = readTouch(raw);
    Point p = down ? calibration.map(raw) : Point{};
    p.x = constrain(p.x, 0, 319);
    p.y = constrain(p.y, 0, 239);
    bool dim = nav.dim;
    gesture.sample(nav, now, down, p);
    if (nav.dim != dim)
      ledcWrite(Backlight, nav.dim ? 30 : 255);
  }
  nav.idle(now);
  if (before.revision != nav.view.revision) {
    immediate = true;
    nextPoll = now;
    if (before.page != nav.view.page || before.offset != nav.view.offset) {
      shown = "";
      status("Loading");
    }
  }
  Result result;
  if (xQueueReceive(results, &result, 0) == pdTRUE) {
    busy = false;
    bool current = nav.current(result.view);
    if (result.pages) {
      if (current) {
        nav.view.offset = result.view.offset;
        nav.pages = result.pages;
        displayFrame();
        now = millis();
        nextPoll = now + 14000;
      }
      xQueueSend(accepted, &current, portMAX_DELAY);
    } else if (current)
      nextPoll = now + 5000;
  }
  bool connected = WiFi.status() == WL_CONNECTED;
  if (!online || now - lastFrame >= 45000)
    status(connected ? "Connecting to Core" : "Joining Wi-Fi");
  static uint32_t tick = 0, retry = 0;
  if (now - tick >= 1000) {
    tick = now;
    metrics();
  }
  if (!connected) {
    if (now - retry >= 20000) {
      WiFi.reconnect();
      retry = now;
    }
  } else if (!busy && (int32_t)(now - nextPoll) >= 0) {
    Selection request = nav.view;
    request.scheduled = !immediate;
    busy = xQueueSend(requests, &request, 0) == pdTRUE;
    if (busy)
      immediate = false;
  }
}
