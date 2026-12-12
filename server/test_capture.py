import json
import uuid
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from test_shopbrain import WorkspaceTests, sample, READ, WRITE

CAPTURE="c"*64

class CaptureTests(WorkspaceTests):
    def setUp(self):
        super().setUp()
        self.server.capture_token=CAPTURE

    def post(self, token, body):
        req=Request(self.base+"/api/capture/purchases",data=json.dumps(body).encode(),
                    method="POST",headers={"Content-Type":"application/json","Authorization":"Bearer "+token})
        try:
            response=urlopen(req,timeout=3)
        except HTTPError as exc:
            response=exc
        with response as r:
            return r.status,json.loads(r.read())

    def item(self):
        return {"request_id":str(uuid.uuid4()),"title":"Black ABS","cost":19.99,"notes":"Amazon; 1 kg"}

    def init(self):
        s=sample()
        s["projects"]=[{"id":"p1","title":"Gridfinity","status":"Active"}]
        self.assertEqual(self.request(token=WRITE,body={"revision":0,"state":s})[0],200)

    def test_capture_scope(self):
        self.init()
        self.assertEqual(self.request(token=CAPTURE)[0],401)
        self.assertEqual(self.request(token=CAPTURE,body={"revision":1,"state":sample()})[0],403)
        self.assertEqual(self.request("/api/capture/projects",token=READ)[0],401)
        self.assertEqual(self.request("/api/capture/projects",token=CAPTURE)[1]["projects"],[{"id":"p1","title":"Gridfinity"}])
        self.assertEqual(self.post(WRITE,self.item())[0],401)

    def test_capture_atomic_and_idempotent(self):
        self.init()
        item=self.item()
        item["project"]="p1"
        status,result=self.post(CAPTURE,item)
        self.assertEqual(status,201)
        self.assertEqual(result["revision"],2)
        self.assertEqual(self.post(CAPTURE,item)[1]["duplicate"],True)
        self.assertEqual(self.post(CAPTURE,{**item,"cost":20})[0],409)
        state=self.request(token=READ)[1]
        self.assertEqual(state["revision"],2)
        self.assertEqual(len(state["state"]["purchases"]),1)
        self.assertEqual(state["state"]["purchases"][0]["status"],"Need to buy")
        self.assertEqual(self.request(token=WRITE,body={"revision":1,"state":sample()})[0],409)

    def test_capture_validation(self):
        self.assertEqual(self.post(CAPTURE,self.item())[0],409)
        self.init()
        for fields in ({"cost":-1},{"cost":"unknown"},{"status":"Purchased"},{"project":"missing"},{"due":"2026-02-31"}):
            status,_=self.post(CAPTURE,{**self.item(),**fields})
            self.assertIn(status,(400,409))
        self.assertEqual(self.request(token=READ)[1]["revision"],1)
