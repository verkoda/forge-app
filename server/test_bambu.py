import json
import unittest
from bambu import Monitor

class PrinterTests(unittest.TestCase):
    def setUp(self):
        self.t = 0
        self.m = Monitor(clock=lambda:self.t)
        self.m.connection(True,"waiting_for_report")

    def report(self, **fields):
        self.m.ingest(json.dumps({"print":fields}).encode())

    def test_partial_reports_and_ams(self):
        self.report(gcode_state="RUNNING",subtask_name="Test",mc_percent=30,
                    mc_remaining_time=20,ams={"tray_now":"1","ams":[{"id":"0","tray":[{"id":"1","tray_type":"PLA","tray_color":"123456FF"}]}]})
        self.report(mc_percent=40,nozzle_temper=220)
        d=self.m.snapshot()
        self.assertEqual(d["job"],"Test")
        self.assertEqual(d["progress"],40)
        self.assertEqual(d["remaining_min"],20)
        self.assertEqual(d["ams"],[{"slot":2,"material":"PLA","color":"#123456","active":True}])

    def test_stale_and_reconnect(self):
        self.report(gcode_state="RUNNING",mc_percent=50)
        self.t=46
        self.assertEqual(self.m.snapshot()["connection"],"stale")
        self.assertIsNone(self.m.snapshot()["progress"])
        self.m.connection(False,"offline")
        self.assertEqual(self.m.snapshot()["connection"],"offline")
        self.m.connection(True,"waiting_for_report")
        self.report(nozzle_temper=200)
        self.assertEqual(self.m.snapshot()["state"],"UNKNOWN")
        self.assertIsNone(self.m.snapshot()["progress"])

    def test_new_job_clears_old_fields(self):
        self.report(gcode_state="RUNNING",task_id="111",subtask_name="Old",mc_percent=100)
        self.report(gcode_state="FINISH")
        self.report(gcode_state="PREPARE",task_id="222")
        self.assertEqual(self.m.snapshot()["job"],"")
        self.assertIsNone(self.m.snapshot()["progress"])

    def test_invalid_payload_and_values(self):
        self.m.ingest(b"not JSON")
        self.assertFalse(self.m.snapshot()["fresh"])
        self.report(gcode_state="RUNNING",mc_percent=900,mc_remaining_time="NaN")
        self.assertIsNone(self.m.snapshot()["progress"])
        self.assertIsNone(self.m.snapshot()["remaining_min"])
        self.assertNotIn("serial",self.m.snapshot())

if __name__ == "__main__":
    unittest.main()
