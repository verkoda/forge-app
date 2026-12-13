import json
import unittest
from bambu import Monitor, request_full_status
from unittest.mock import Mock
from types import SimpleNamespace

class PrinterTests(unittest.TestCase):
    def setUp(self):
        self.t = 0
        self.m = Monitor(clock=lambda:self.t)
        self.m.connection(True,"waiting_for_report")

    def report(self, **fields):
        self.m.ingest(json.dumps({"print":fields}).encode())

    def test_full_status_request_is_read_only(self):
        client = Mock()
        client.publish.return_value.rc = 0
        self.assertTrue(request_full_status(client,"TEST1234",[SimpleNamespace(is_failure=False)]))
        client.publish.assert_called_once()
        args, kwargs = client.publish.call_args
        self.assertEqual(args[0],"device/TEST1234/request")
        self.assertEqual(json.loads(args[1]),{"pushing":{"sequence_id":"0","command":"pushall"}})
        self.assertEqual(kwargs,{"qos":0,"retain":False})

    def test_no_full_status_request_on_failed_subscription(self):
        client = Mock()
        self.assertFalse(request_full_status(client,"TEST1234",[SimpleNamespace(is_failure=True)]))
        self.assertFalse(request_full_status(client,"TEST1234",[]))
        client.publish.assert_not_called()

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
