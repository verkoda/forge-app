#pragma once
#include "ui.h"
#include <XPT2046_Touchscreen.h>

// Candidate CYD resistive bus. Require actual target measurements before
// enabling gestures.
constexpr int TouchClock = 25, TouchIn = 39, TouchOut = 32, TouchSelect = 33,
              TouchIRQ = 36;
SPIClass touchBus(VSPI);
XPT2046_Touchscreen touch(TouchSelect);
Calibration calibration{};
bool calibrated = false;

bool readTouch(Point &p) {
  if (digitalRead(TouchIRQ) != LOW)
    return false;
  auto raw = touch.getPoint();
  if (raw.z < 300 || raw.x <= 0 || raw.x >= 4095 || raw.y <= 0 || raw.y >= 4095)
    return false;
  p = {raw.x, raw.y};
  return true;
}
void beginTouch() {
  pinMode(TouchIRQ, INPUT);
  touchBus.begin(TouchClock, TouchIn, TouchOut, TouchSelect);
  touch.begin(touchBus);
  touch.setRotation(1); // raw basis only, mapping is learned in LCD rotation 3
  calibrated = prefs.getBytesLength("cal3") == sizeof calibration &&
               prefs.getBytes("cal3", &calibration, sizeof calibration) ==
                   sizeof calibration &&
               calibration.valid();
}

// Boot-only wizard. Never block a running poll or OTA. Require separate pen-up
// events.
bool collect(Point &out) {
  uint32_t started = millis();
  Point first{}, p{};
  int count = 0, x = 0, y = 0, up = 0;
  while (millis() - started < 20000) {
    delay(12);
    if (!readTouch(p)) {
      if (++up >= 5 && count >= 7) {
        out = {x / count, y / count};
        return true;
      }
      if (up >= 5)
        count = x = y = 0;
      continue;
    }
    up = 0;
    if (!count || abs(p.x - first.x) > 90 || abs(p.y - first.y) > 90) {
      first = p;
      count = x = y = 0;
    }
    if (count < 15) {
      x += p.x;
      y += p.y;
      count++;
    }
  }
  return false;
}
bool runCalibration() {
  Calibration trial{};
  for (unsigned i = 0; i < 9; i++) {
    lcd.fillScreen(TFT_BLACK);
    lcd.setTextSize(1);
    lcd.setTextColor(TFT_WHITE);
    lcd.drawCentreString("Hold target, then lift", 160, 64, 1);
    lcd.drawCentreString(VERSION, 160, 165, 1);
    auto t = targets[i];
    lcd.drawCircle(t.x, t.y, 10, TFT_GREEN);
    lcd.drawFastHLine(t.x - 8, t.y, 17, TFT_WHITE);
    lcd.drawFastVLine(t.x, t.y - 8, 17, TFT_WHITE);
    Point p;
    if (!collect(p))
      return false;
    if (i == 0)
      trial.a = p;
    else if (i == 1)
      trial.b = p;
    else if (i == 2)
      trial.c = p;
    else if (!trial.accepts(p, t))
      return false;
  }
  if (prefs.putBytes("cal3", &trial, sizeof trial) != sizeof trial)
    return false;
  calibration = trial;
  calibrated = true;
  return true;
}
