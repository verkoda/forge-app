import json
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import codex_usage as usage
import test_shopbrain as suite


class UsageTests(unittest.TestCase):
    setUp = suite.WorkspaceTests.setUp
    tearDown = suite.WorkspaceTests.tearDown
    request = suite.WorkspaceTests.request
    sample = {"fiveHour":{"remaining":0,"reset":1900000000}}

    def post(self, key, data):
        req = Request(self.base+"/api/system/codex", data=json.dumps(data).encode(),
                      headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
        try:
            with urlopen(req,timeout=3) as response:
                return response.status
        except HTTPError as e:
            return e.code

    def test_scoped_upload(self):
        key = usage.upload_key(suite.WRITE)
        for token in (suite.READ, suite.WRITE, "c"*64):
            self.assertEqual(self.post(token,self.sample),401)
        self.assertEqual(self.request(token=key)[0],401)
        self.assertEqual(self.request(token=key,body={})[0],403)
        self.assertEqual(self.post(key,self.sample),200)
        self.assertEqual(self.request("/api/system",suite.READ)[1]["codex"]["windows"],self.sample)
        self.assertEqual(self.request(token=suite.READ)[1]["revision"],0)

    def test_invalid(self):
        for data in ({},dict(self.sample,extra="no"),{"weekly":{"remaining":True,"reset":2}},
                     {"weekly":{"remaining":101,"reset":3}},{"fiveHour":None}):
            self.assertEqual(self.post(usage.upload_key(suite.WRITE),data),400)

    def test_window_mapping(self):
        bucket = {"primary":{"usedPercent":33,"resetsAt":123,"windowDurationMins":10080},"secondary":None}
        self.assertEqual(usage.summary({"rateLimitsByLimitId":{"codex":bucket}}),{"weekly":{"remaining":67,"reset":123}})
        with self.assertRaises(ValueError):
            usage.summary({"rateLimitsByLimitId":{"other":bucket}})
