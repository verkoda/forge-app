#pragma once
#include <math.h>
#include <stdint.h>
#include <stdlib.h>

enum Page { Overview, Loose, System, Codex, Quest, Printer, Device };
constexpr const char *names[] = {"overview", "loose",   "system", "codex",
                                 "quest",    "printer", "device"};
struct Point {
  int x, y;
};
constexpr int Footer = 202;
struct Selection {
  Page page = Overview;
  unsigned offset = 0, revision = 0;
  bool scheduled = false;
};
struct Navigation {
  Selection view;
  Page origin = Overview;
  unsigned saved = 0, pages = 1;
  uint32_t activity = 0;
  bool dim = false;
  void go(Page p, unsigned offset = 0) {
    if (p > System && view.page <= System) {
      origin = view.page;
      saved = view.offset;
    }
    pages = 1;
    view = {p, offset, view.revision + 1};
  }
  bool current(const Selection &reply) const {
    return view.revision == reply.revision && view.page == reply.page;
  }
  void idle(uint32_t now) {
    if (view.page != Overview && now - activity >= 60000)
      go(Overview);
  }
  bool control(Point p) const {
    if (p.y >= Footer)
      return true;
    if (view.page > System)
      return p.y < 44 && p.x < 88;
    if (view.page == System)
      return p.y < 44 && p.x >= 200;
    return view.page == Overview && p.y >= 32;
  }
  void tap(Point p) {
    if (p.y >= Footer) {
      if (p.x < 210)
        go(Page(p.x / 70));
      else if (view.page != Device)
        go(Device);
    } else if (view.page > System) {
      if (p.y < 44 && p.x < 88)
        go(origin, saved);
    } else if (view.page == System && p.y < 44 && p.x >= 200)
      go(System);
    else if (view.page == Overview && p.y >= 32)
      go(p.y < 98 ? Quest : p.y < 164 ? Codex : Printer);
  }
  void swipe(int dx, int dy) {
    if (abs(dx) >= 48 && abs(dx) > abs(dy) * 1.35) {
      int base = view.page > System ? origin : view.page;
      go(Page((base + (dx < 0 ? 1 : 2)) % 3));
    } else if ((view.page == Loose || view.page == Quest) && abs(dy) >= 42 &&
               abs(dy) > abs(dx) * 1.35) {
      if (dy < 0 && view.offset + 1 < pages)
        go(view.page, view.offset + 1);
      else if (dy > 0 && view.offset)
        go(view.page, view.offset - 1);
    }
  }
};
// Sample continuously. Brief gaps in contact are ignored and a hold consumes
// release.
struct Gesture {
  bool active = false, held = false, moved = false;
  uint32_t start = 0, last = 0;
  Point first{}, end{};
  void sample(Navigation &nav, uint32_t now, bool down, Point p) {
    if (down) {
      nav.activity = last = now;
      if (!active) {
        first = p;
        start = now;
        active = true;
        held = moved = false;
      }
      end = p;
      moved |= abs(p.x - first.x) > 14 || abs(p.y - first.y) > 14;
      if (!held && !moved && now - start >= 750) {
        held = true;
        if (!nav.control(first))
          nav.dim = !nav.dim;
      }
    } else if (active && now - last >= 45) {
      active = false;
      if (held || last - start < 25)
        return;
      if (moved)
        nav.swipe(end.x - first.x, end.y - first.y);
      else if (last - start < 600)
        nav.tap(first);
    }
  }
};
// Learn both axes (including swapped or inverted wiring) from measured targets.
constexpr Point targets[] = {{18, 18},   {301, 18},  {18, 221},
                             {301, 221}, {160, 120}, {160, 12},
                             {306, 120}, {160, 227}, {13, 120}};
struct Calibration {
  Point a, b, c;
  int64_t det() const {
    return int64_t(b.x - a.x) * (c.y - a.y) - int64_t(b.y - a.y) * (c.x - a.x);
  }
  bool valid() const { return llabs(det()) > 1000000; }
  Point map(Point p) const {
    double d = det();
    return {
        18 + (int)lround(
                 283.0 *
                 ((p.x - a.x) * (c.y - a.y) - (p.y - a.y) * (c.x - a.x)) / d),
        18 + (int)lround(
                 203.0 *
                 ((b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x)) / d)};
  }
  bool accepts(Point raw, Point expected) const {
    if (!valid())
      return false;
    Point p = map(raw);
    return abs(p.x - expected.x) <= 12 && abs(p.y - expected.y) <= 12;
  }
};
