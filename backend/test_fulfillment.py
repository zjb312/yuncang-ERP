import unittest
from concurrent.futures import ThreadPoolExecutor
import main
import test_main


class FulfillmentTests(unittest.TestCase):
    setUp = test_main.ERPTests.setUp
    state = test_main.ERPTests.state
    post = test_main.ERPTests.post
    stock = test_main.ERPTests.stock

    def test_partial_return_payment_and_finish(self):
        for kind, action, sign in (("sales","ship",-1), ("purchases","receive",1)):
            start = self.stock(1)
            key = self.post(kind, dict(partner_id=1, items=[
                dict(product_id=1, qty=5, price=1.01), dict(product_id=2, qty=1, price=3)]))
            path = f"{kind}/{key}/{action}"
            batch = dict(reference=f"batch-{kind}", note="首批", items=[dict(product_id=1, qty=2)])
            with ThreadPoolExecutor(2) as pool:
                codes = list(pool.map(lambda _: self.client.post("/api/"+path,json=batch).status_code, range(2)))
            self.assertEqual(sorted(codes),[200,409])
            self.assertEqual(self.stock(1),start+sign*2)
            order = self.state()[kind][0]
            self.assertEqual(order["status"], "部分发货" if sign==-1 else "部分入库")
            self.assertEqual(order["due_cents"],202)
            self.assertEqual(order["fulfillments"][0]["username"],"admin")
            self.post(f"{kind}/{key}/cancel", code=409)
            self.post(path,dict(batch,reference="exceeded",items=[dict(product_id=1,qty=4)]),409)
            ref = dict(kind=kind,order_id=key)
            self.post("returns",dict(ref,product_id=2,qty=1),409)
            self.post("returns",dict(ref,product_id=1,qty=1))
            self.post("payments",dict(ref,cents=102),409)
            self.post("payments",dict(ref,cents=101))
            self.post(path)
            order = self.state()[kind][0]
            self.assertEqual(self.stock(1),start+sign*4)
            self.assertEqual(order["due_cents"],603)
            self.assertEqual(len(order["fulfillments"]),2)
            self.assertEqual([i["fulfilled_qty"] for i in order["items"]],[5,1])
            self.post(path,code=409)

    def test_legacy_and_rollback(self):
        with main.database() as db:
            db.execute("DELETE FROM fulfillments")
        main.initialize()
        legacy = next(x for x in self.state()["sales"] if x["id"]==1)
        self.assertEqual(legacy["items"][0]["fulfilled_qty"],20)
        self.assertEqual(legacy["due_cents"],178000)
        key = self.post("sales",dict(partner_id=1,items=[
            dict(product_id=1,qty=5,price=1),dict(product_id=2,qty=10000,price=1)]))
        before = self.state()
        self.post(f"sales/{key}/ship",dict(reference="batch-rollback",
            items=[dict(product_id=1,qty=2),dict(product_id=2,qty=10000)]),409)
        self.assertEqual(self.state(),before)
