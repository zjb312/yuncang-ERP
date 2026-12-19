import unittest
from concurrent.futures import ThreadPoolExecutor

import test_main


class LedgerTests(unittest.TestCase):
    setUp = test_main.ERPTests.setUp
    post = test_main.ERPTests.post
    state = test_main.ERPTests.state
    stock = test_main.ERPTests.stock

    def test_count(self):
        data = dict(product_id=1, warehouse_id=2, expected=0, actual=4)
        before = self.stock(1)
        self.post("counts", data)
        self.assertEqual(self.stock(1), before+4)
        updated = self.state()
        self.post("counts", data, 409)
        self.assertEqual(updated, self.state())
        self.post("counts", dict(data, expected=4))
        self.assertEqual(len(updated["movements"]), len(self.state()["movements"]))
        self.post("counts", dict(data, expected=4, actual=0))
        self.assertEqual(self.stock(1), before)

    def test_refunds(self):
        for kind, action in [("sales", "ship"), ("purchases", "receive")]:
            items = [dict(product_id=1, qty=1, price=0.1), dict(product_id=2, qty=3, price=0.29)]
            order = self.post(kind, dict(partner_id=1, items=items))
            ref = dict(kind=kind, order_id=order)
            returned = dict(ref, product_id=2, qty=2)
            self.post("returns", returned, 409)
            self.post("payments", dict(ref, cents=1), 409)
            self.post(f"{kind}/{order}/{action}")
            self.post("payments", dict(ref, cents=98), 409)
            self.post("payments", dict(ref, cents=97))
            self.post("payments", dict(ref, cents=-1), 409)
            before = self.stock(2)
            self.post("returns", returned)
            self.assertEqual(self.stock(2), before+(2 if kind == "sales" else -2))
            self.post("returns", returned, 409)
            self.post("returns", dict(returned, product_id=3), 409)
            invoice = self.state()[kind][0]
            self.assertEqual(invoice["due_cents"], -58)
            self.assertEqual(invoice["items"][1]["returned_qty"], 2)
            self.post("payments", dict(ref, cents=-59), 409)
            self.post("payments", dict(ref, cents=-58))
            self.assertEqual(self.state()[kind][0]["due_cents"], 0)

    def test_concurrent_receipts(self):
        data = dict(kind="sales", order_id=1, cents=self.state()["sales"][-1]["due_cents"])
        with ThreadPoolExecutor(2) as pool:
            statuses = list(pool.map(lambda _: self.client.post("/api/payments", json=data).status_code, range(2)))
        self.assertEqual(sorted(statuses), [200, 409])
