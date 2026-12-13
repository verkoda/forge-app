import unittest
from datetime import datetime
from mini import allowance, focus, render, packet


class MiniTests(unittest.TestCase):
    def test_priority(self):
        state = dict(
            projects=[
                dict(
                    id="q",
                    title="Quest",
                    hyperfixation=True,
                    missions='[{"id":"m","title":"Build"}]',
                )
            ],
            tasks=[
                dict(project="q", id="a", title="Loose"),
                dict(project="q", id="b", title="Mission task", mission="m"),
            ],
        )
        self.assertEqual(focus(state), ("Quest", "Mission task"))
        state["focus"] = "a"
        self.assertEqual(focus(state), ("Quest", "Loose"))
        state["tasks"][0]["done"] = True
        self.assertEqual(focus(state), ("Quest", "Mission task"))

    def test_stale_printer(self):
        def frame(printer):
            return packet(
                render("Desk", "Long task " * 15, printer, datetime(2026, 12, 13, 12))
            )

        stale = frame(dict(fresh=False, state="FINISH"))
        self.assertEqual(stale, frame({}))
        self.assertNotEqual(stale, frame(dict(fresh=True, state="FINISH")))
        self.assertEqual(len(stale), 6 + 512 + 320 * 240 + 4)

    def test_allowances(self):
        now = datetime(2026, 12, 13, 10)
        stamp = now.timestamp()
        sample = dict(
            sampled=stamp,
            windows=dict(
                fiveHour=dict(remaining=0, reset=stamp + 3600),
                weekly=dict(remaining=100, reset=stamp + 86400),
            ),
        )
        self.assertEqual(allowance(sample, "fiveHour", now), (0, "11:00 AM"))
        self.assertEqual(allowance(sample, "weekly", now), (100, "Mon 10:00 AM"))
        sample["windows"]["fiveHour"]["reset"] = stamp
        self.assertEqual(allowance(sample, "fiveHour", now), (None, "Updating"))
        self.assertEqual(allowance(sample, "weekly", now)[0], 100)
        for age in (901, -121):
            sample["sampled"] = stamp - age
            self.assertEqual(allowance(sample, "weekly", now), (None, "Stale"))
        self.assertEqual(allowance(None, "weekly", now), (None, "Unavailable"))
