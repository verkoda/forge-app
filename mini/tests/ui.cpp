#include "../src/ui.h"
#include <cassert>
#include <cstdio>
#include <initializer_list>
int main() {
  Navigation n;
  Gesture g;
  uint32_t t = 100;
  auto input = [&](Point start, Point finish, unsigned duration) {
    g.sample(n, t, true, start);
    g.sample(n, t + duration, true, finish);
    g.sample(n, t + duration + 12, false, {});
    g.sample(n, t + duration + 52, false, {});
    t += duration + 90;
  };
  auto tap = [&](int x, int y) { input({x, y}, {x, y}, 60); };
  input({150, 80}, {150, 80}, 10);
  assert(n.view.page == Overview);
  input({240, 80}, {50, 100}, 230);
  assert(n.view.page == Loose);
  n.pages = 2;
  input({100, 160}, {110, 70}, 180);
  assert(n.view.offset == 1);
  tap(255, 220);
  assert(n.view.page == Device);
  tap(40, 20);
  assert(n.view.page == Loose && n.view.offset == 1);
  n.swipe(0, 60);
  assert(n.view.offset == 0);
  n.swipe(-60, 1);
  assert(n.view.page == System);
  auto pending = n.view;
  unsigned rev = n.view.revision;
  tap(240, 24);
  assert(n.view.revision == rev + 1);
  assert(!n.current(pending));
  assert(n.current(n.view));
  n.swipe(-60, 0);
  assert(n.view.page == Overview);
  n.swipe(60, 0);
  assert(n.view.page == System);
  for (int i = 2; i >= 0; i--) {
    tap(35 + 70 * i, 221);
    assert(n.view.page == i);
  }
  for (auto page : {Quest, Codex, Printer}) {
    tap(120, page == Quest ? 55 : page == Codex ? 122 : 178);
    assert(n.view.page == page);
    tap(22, 18);
    assert(n.view.page == Overview);
  }
  input({130, 120}, {130, 120}, 800);
  assert(n.view.page == Overview && !n.dim);
  input({130, 16}, {131, 14}, 800);
  assert(n.dim);
  tap(100, 220);
  n.idle(n.activity + 59999);
  assert(n.view.page == Loose);
  n.idle(n.activity + 60000);
  assert(n.view.page == Overview && n.dim);
  input({130, 16}, {130, 16}, 800);
  assert(!n.dim);
  Calibration flat{};
  assert(!flat.valid());
  for (int flip : {1, -1}) {
    auto raw = [&](Point p) {
      return Point{2000 + flip * (p.y - 120) * 14, 2000 - (p.x - 160) * 11};
    };
    Calibration c{raw(targets[0]), raw(targets[1]), raw(targets[2])};
    for (auto p : targets)
      assert(c.accepts(raw(p), p));
    assert(!c.accepts(raw({160, 160}), {160, 120}));
    for (int x = 0; x < 320; x += 5)
      for (int y = 0; y < 240; y += 5)
        assert(c.accepts(raw({x, y}), {x, y}));
  }
  puts("Navigation, debounce, holds, wrap, pagination, idle and simulated "
       "calibration passed");
}
