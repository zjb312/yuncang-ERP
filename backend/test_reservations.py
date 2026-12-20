import unittest
from concurrent.futures import ThreadPoolExecutor

import main
import test_main


class ReservationTests(unittest.TestCase):
    setUp = test_main.ERPTests.setUp
    post = test_main.ERPTests.post
    state = test_main.ERPTests.state

    def setup_order(self):
        self.pid = self.post("products",dict(sku="RES",name="预留原料",unit="个",stock=10))
        self.order = dict(partner_id=1,product_id=self.pid,qty=12,price=3)
        self.key = self.post("sales",self.order)
        self.path = f"sales/{self.key}/"

    def sale(self):
        return next(x for x in self.state()["sales"] if x["id"]==self.key)

    def balance(self):
        row = next(x for x in self.state()["stocks"] if x["product_id"]==self.pid and x["warehouse_id"]==1)
        return row["qty"],row["reserved"],row["available"]

    def items(self,n):
        return dict(items=[dict(product_id=self.pid,qty=n)])

    def test_pick_partial_and_release(self):
        self.setup_order()
        self.post(self.path+"reserve", self.items(8))
        self.post(self.path+"pick", self.items(6))
        self.post(self.path+"release", self.items(3))
        self.assertEqual(self.sale()["items"][0]["picked_qty"],5)
        self.post(self.path+"reserve", {})
        main.initialize()
        self.assertEqual(self.balance(),(10,10,0))
        self.post(self.path+"ship",dict(**self.items(3),reference="shipment-1"))
        self.assertEqual(self.balance(),(7,7,0))
        self.assertEqual(self.sale()["items"][0]["picked_qty"],2)
        self.post(self.path+"cancel",code=409)
        self.post(self.path+"ship",code=409)
        self.assertEqual(self.balance(),(7,7,0))
        self.post("movements",dict(product_id=self.pid,qty=2,reason="补货"))
        self.post(self.path+"ship")
        self.assertEqual(self.balance(),(0,0,0))
        self.assertEqual([x["action"] for x in self.sale()["reservation_history"]],
                         ["reserve","pick","release","reserve","ship","ship"])

    def test_locked_stock(self):
        self.setup_order()
        self.post(self.path+"reserve")
        other = self.post("sales",dict(self.order,qty=1))
        job = self.post("production",dict(product_id=1,material_id=self.pid,qty=1,material_qty=1))
        before = self.state()
        self.post(f"sales/{other}/ship",code=409)
        self.post(f"production/{job}/start",code=409)
        self.post("movements",dict(product_id=self.pid,qty=-1,reason="盘亏"),409)
        self.post("transfers",dict(product_id=self.pid,qty=1,from_id=1,to_id=2),409)
        self.post("counts",dict(product_id=self.pid,expected=10,actual=9,warehouse_id=1),409)
        self.post("scans",dict(warehouse_id=1,direction="out",reference="scan-test",
                 items=[dict(product_id=self.pid,code="RES",qty=1)]),409)
        self.assertEqual(before,self.state())
        self.post(self.path+"cancel")
        self.assertEqual(self.balance(),(10,0,10))
        self.post(f"sales/{other}/ship")

    def test_version_and_competing_orders(self):
        self.setup_order()
        payload = dict(**self.items(2),version=0)
        with ThreadPoolExecutor(2) as pool:
            codes=list(pool.map(lambda _:self.client.post("/api/"+self.path+"reserve",json=payload).status_code,range(2)))
        self.assertEqual(sorted(codes),[200,409])
        second = self.post("sales",self.order)
        with ThreadPoolExecutor(2) as pool:
            codes=list(pool.map(lambda k:self.client.post(f"/api/sales/{k}/reserve",json=self.items(8)).status_code,
                                [self.key,second]))
        self.assertEqual(sorted(codes),[200,409])
        self.assertEqual(self.balance(),(10,10,0))
        self.post("settings",dict(approval_enabled=True))
        pending = self.post("sales",self.order)
        self.post(f"sales/{pending}/reserve",code=409)
