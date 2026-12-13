import unittest
import uuid
from forge_link import parse_command,poll,COMMAND_HEADER,RECEIPT_HEADER

class Mailbox:
    def __init__(self,rows):
        self.commands=[COMMAND_HEADER]+rows
        self.receipts=[RECEIPT_HEADER]
        self.fail=False
    def read(self,r):
        return self.commands if r.startswith("Commands!") else self.receipts
    def receipt(self,index,row):
        if self.fail:
            self.fail=False
            raise OSError("simulated receipt failure")
        while len(self.receipts)<index: self.receipts.append([])
        self.receipts[index-1]=row

class LinkTests(unittest.TestCase):
    def row(self):
        return [str(uuid.uuid4()),"add_purchase","Hex drivers",19.95,"Amazon","https://example.com/item","",""]
    def test_valid_and_no_invented_price(self):
        row=self.row()
        p=parse_command(row)
        self.assertEqual(p["cost"],19.95)
        self.assertEqual(p["retailer"],"Amazon")
        self.assertEqual(p["product_url"],row[5])
        row[3]=""
        with self.assertRaises(ValueError):
            parse_command(row)
    def test_reject_formula_and_unknown_action(self):
        row=self.row()
        row[2]="=IMPORTXML(A1)"
        with self.assertRaises(ValueError):
            parse_command(row)
        row=self.row()
        row[1]="delete_purchase"
        with self.assertRaises(ValueError):
            parse_command(row)
    def test_receipt_prevents_replay(self):
        mailbox=Mailbox([self.row()])
        calls=[]
        def capture(p):
            calls.append(p)
            return ["saved",1,"stray-"+p["request_id"],"Need to buy"]
        poll(mailbox,capture)
        poll(mailbox,capture)
        self.assertEqual(len(calls),1)
        self.assertEqual(mailbox.receipts[1][1],"saved")
    def test_lost_receipt_retries_same_id(self):
        mailbox=Mailbox([self.row()])
        mailbox.fail=True
        seen={}
        def capture(p):
            rid=p["request_id"]
            duplicate=rid in seen
            seen[rid]=True
            return ["duplicate" if duplicate else "saved",1,"stray-"+p["request_id"],"Need to buy"]
        with self.assertRaises(OSError):
            poll(mailbox,capture)
        poll(mailbox,capture)
        self.assertEqual(len(seen),1)
        self.assertEqual(mailbox.receipts[1][1],"duplicate")
    def test_conflict_and_missing_id_do_not_starve_next(self):
        row=self.row()
        other=self.row()
        other[0]=row[0]
        other[2]="Other"
        box=Mailbox([row,other,["","bad"],self.row()])
        poll(box,lambda p:["saved",2,"purchase","Need to buy"])
        self.assertEqual([r[1] for r in box.receipts[1:]],["rejected"]*3+["saved"])

    def test_bad_cells(self):
        for index,values in [(0,["bad",str(uuid.uuid4()).upper()]),(3,[True,"5","",3.001,-1,float("inf")]),
                             (5,["javascript:alert(1)","https://u:p@example.com/","https://host.local","http://127.0.0.1","https://example.com/\n","#"]),
                             (7,[" =NOW()",False])]:
            for v in values:
                row=self.row()
                row[index]=v
                with self.subTest(value=v), self.assertRaises(ValueError):
                    parse_command(row)

    def test_offline_retry_and_batch_bound(self):
        from forge_link import cycle
        box=Mailbox([self.row() for _ in range(7)])
        state={}
        read=box.read
        def offline(*args):
            raise TimeoutError("private")
        box.read=offline
        capture=lambda p:["saved",1,"stray-"+p["request_id"],"Need to buy"]
        cycle(box,capture,state)
        self.assertIsNone(state["pending"])
        self.assertNotIn("private",str(state))
        box.read=lambda r:[["key","value"],["protocol","forge-link/1"]] if r.startswith("Status") else read(r)
        box.status=lambda *args:None
        cycle(box,capture,state)
        self.assertEqual(state["pending"],2)
        cycle(box,capture,state)
        self.assertEqual((state["pending"],state["state"]),(0,"connected"))

    def test_real_core_after_lost_receipt_and_worker_restart(self):
        import forge_link as link
        import test_shopbrain as fixture
        from unittest.mock import patch
        core=fixture.WorkspaceTests()
        core.setUp()
        self.addCleanup(core.tearDown)
        core.server.capture_token="c"*64
        fixture.write_state(core.path,0,fixture.sample())
        row=self.row()
        box=Mailbox([row])
        box.fail=True
        with patch.object(link,"LOCAL_CAPTURE",core.base+"/api/capture/purchases"):
            def capture(p):
                return link.local_capture("c"*64,p)
            with self.assertRaises(RuntimeError):
                link.local_capture("d"*64,parse_command(row))
            with self.assertRaises(OSError):
                poll(box,capture)
            fresh=Mailbox([row,row])
            poll(fresh,capture)
            self.assertEqual([r[1] for r in fresh.receipts[1:]],["duplicate","duplicate"])
            self.assertEqual(capture(dict(parse_command(row),title="different"))[0],"rejected")
            self.assertFalse(fixture.write_state(core.path,1,fixture.sample())[0])
            with fixture.connect(core.path) as db:
                saved=fixture.snapshot(db)
                self.assertEqual(saved["revision"],2)
                item,=saved["state"]["purchases"]
                self.assertEqual((item["retailer"],item["product_url"],item["status"]),(row[4],row[5],"Need to buy"))

    def test_literals_only(self):
        from forge_link import literal_rows
        rows=literal_rows([{"values":[{"userEnteredValue":{"numberValue":0}},
            {"userEnteredValue":{"formulaValue":"=1+2"}},{"effectiveValue":{"numberValue":7}}]}])
        self.assertEqual(rows,[[0,"=formula"]])
