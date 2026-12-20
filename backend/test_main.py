import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
import main


class ERPTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(main, "DB", Path(tmp)/"test.db"))
        self.enterContext(patch.dict(main.os.environ, {"ERP_PASSWORD": "admin"}))
        self.client = self.enterContext(TestClient(main.app))
        token = self.client.post("/api/login", json={"username":"admin","password":"admin"}).json()["token"]
        self.client.headers["Authorization"] = f"Bearer {token}"

        self.client.post("/api/settings",json={"approval_enabled":False}).raise_for_status()

    def post(self, path, data=None, code=200):
        res = self.client.post("/api/"+path, json=data)
        self.assertEqual(res.status_code, code, res.text)
        return res.json().get("id")

    def state(self):
        return self.client.get("/api/state").json()

    def stock(self, pid):
        return next(p["stock"] for p in self.state()["products"] if p["id"] == pid)

    def test_workflow(self):
        a = self.post("products", dict(sku="A",name="材料",unit="米"))
        b = self.post("products", dict(sku="B",name="成品",unit="件"))
        po = self.post("purchases", dict(partner_id=1,product_id=a,qty=10,price=1.2))
        self.post(f"purchases/{po}/receive")
        mo = self.post("production", dict(material_id=a,material_qty=6,product_id=b,qty=3))
        self.post(f"production/{mo}/finish", code=409)
        self.post(f"production/{mo}/start")
        self.post(f"production/{mo}/finish")
        self.assertEqual(self.stock(a), 4)
        self.assertEqual(self.stock(b), 3)
        so = self.post("sales", dict(partner_id=1,product_id=b,qty=4,price=10))
        before = self.state()
        self.post(f"sales/{so}/ship", code=409)
        self.assertEqual(self.state(), before)
        self.post("movements", dict(product_id=b,qty=2,reason="盘盈"))
        with ThreadPoolExecutor(2) as pool:
            codes = list(pool.map(lambda _: self.client.post(f"/api/sales/{so}/ship").status_code, range(2)))
        self.assertEqual(sorted(codes), [200,409])
        self.assertEqual(self.stock(b), 1)

    def test_multiple_items(self):
        a, b = self.stock(1), self.stock(2)
        items = [dict(product_id=1, qty=2, price=0.1), dict(product_id=2, qty=b+1, price=0.25)]
        data = dict(partner_id=1, items=items)
        sale = self.post("sales", data)
        before = self.state()
        self.assertEqual(before["sales"][0]["items"], [dict(i,fulfilled_qty=0,returned_qty=0,reserved_qty=0,picked_qty=0) for i in items])
        self.post(f"sales/{sale}/ship", code=409)
        self.assertEqual(self.state(), before)
        purchase = self.post("purchases", data)
        self.post(f"purchases/{purchase}/receive")
        self.assertEqual((self.stock(1), self.stock(2)), (a+2, 2*b+1))
        self.post(f"sales/{sale}/ship")
        self.assertEqual((self.stock(1), self.stock(2)), (a, b))
        items[1]["product_id"] = 1
        self.post("sales", data, 422)
        self.post("purchases", dict(partner_id=1, items=[]), 422)

    def test_upgrade(self):
        before = self.state()
        with main.database() as db:
            db.execute("DROP TABLE sales_extras")
            db.execute("DROP TABLE purchases_extras")
        main.initialize()
        self.assertEqual(before, self.state())
        self.assertEqual(len(before["sales"][0]["items"]), 1)

    def test_controls(self):
        self.post("sales/2/cancel")
        self.post("sales/2/ship", code=409)
        self.post("products", dict(sku="YC-0001",name="重复",unit="台"),409)
        self.post("movements", dict(product_id=1,qty=0,reason="测试"),422)
        self.post("sales", {},422)
        self.post("logout")
        self.assertEqual(self.client.get("/api/state").status_code,401)

    def test_transfers_and_category(self):
        cat = self.post("categories", dict(name="其他"))
        w = self.post("warehouses", dict(name="新仓"))
        pid = self.post("products", dict(sku="T", name="商品", unit="台", stock=5, warehouse_id=w))
        self.post(f"products/{pid}/categorize", dict(category_id=cat))
        self.assertEqual(self.state()["products"][0]["category_id"], cat)
        data = dict(from_id=w, to_id=1, product_id=pid, qty=3)
        self.post("transfers", data)
        self.assertEqual(self.stock(pid), 5)
        before = self.state()
        self.assertEqual([r["balance"] for r in before["movements"][:2]], [3, 2])
        self.post("transfers", data, 409)
        self.post("transfers", dict(data, to_id=w), 422)
        self.assertEqual(before, self.state())
        so = self.post("sales", dict(partner_id=1, product_id=pid, qty=3, price=1, warehouse_id=w))
        self.post(f"sales/{so}/ship", code=409)
        po = self.post("purchases", dict(partner_id=1, product_id=pid, qty=1, price=1, warehouse_id=w))
        self.post(f"purchases/{po}/receive")
        self.post(f"sales/{so}/ship")
        self.assertEqual(self.stock(pid), 3)

    def test_bom(self):
        items = [dict(material_id=1, qty=2), dict(material_id=2, qty=3)]
        self.post("boms", dict(product_id=1, items=items), 422)
        bom = self.post("boms", dict(product_id=8, items=items))
        order = self.post("production", dict(bom_id=bom, qty=2, warehouse_id=2))
        self.post("transfers", dict(product_id=1, qty=4, from_id=1, to_id=2))
        before = self.state()
        self.assertEqual([x["qty"] for x in before["production"][0]["items"]], [4, 6])
        self.post(f"production/{order}/start", code=409)
        self.assertEqual(before, self.state())
        self.post("transfers", dict(product_id=2, qty=6, from_id=1, to_id=2))
        self.post(f"production/{order}/start")
        self.post(f"production/{order}/finish")
        self.assertEqual({s["product_id"]: s["qty"] for s in self.state()["stocks"]
                          if s["warehouse_id"] == 2 and s["product_id"] in (1, 2, 8)}, {1:0, 2:0, 8:2})
