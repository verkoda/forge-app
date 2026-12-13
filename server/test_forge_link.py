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
    def append_receipt(self,row):
        if self.fail:
            self.fail=False
            raise OSError("simulated receipt failure")
        self.receipts.append(row)

class LinkTests(unittest.TestCase):
    def row(self):
        return [str(uuid.uuid4()),"add_purchase","Hex drivers",19.95,"Amazon","https://example.com/item","",""]
    def test_valid_and_no_invented_price(self):
        row=self.row()
        p=parse_command(row)
        self.assertEqual(p["cost"],19.95)
        self.assertIn("Retailer: Amazon",p["notes"])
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
            return ["saved",1,"purchase","Need to buy"]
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
            return ["duplicate" if duplicate else "saved",1,"purchase","Need to buy"]
        with self.assertRaises(OSError):
            poll(mailbox,capture)
        poll(mailbox,capture)
        self.assertEqual(len(seen),1)
        self.assertEqual(mailbox.receipts[1][1],"duplicate")
    def test_duplicate_rows_fail_before_writes(self):
        row=self.row()
        with self.assertRaises(RuntimeError):
            poll(Mailbox([row,row]),lambda p:self.fail("unexpected write"))
