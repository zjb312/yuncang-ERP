import unittest
import test_main


class BarcodeTests(unittest.TestCase):
    setUp = test_main.ERPTests.setUp
    state = test_main.ERPTests.state
    post = test_main.ERPTests.post
    stock = test_main.ERPTests.stock

    def test_scan_batch(self):
        self.post("barcodes", {"product_id":1,"code":"ALT-01"})
        self.post("barcodes", {"product_id":2,"code":"alt-01"},409)
        self.post("barcodes", {"product_id":2,"code":"YC-0001"},409)
        self.post("products",dict(sku="alt-01",name="编码冲突",unit="件"),409)
        start = self.stock(1)
        batch = dict(direction="out", warehouse_id=1, reference="check-001", items=[
            dict(product_id=1,code="alt-01",qty=2),
            dict(product_id=2,code="YC-0002",qty=1000000)])
        before = self.state()
        self.post("scans",batch,409)
        self.assertEqual(self.state(),before)
        batch["items"][1]["qty"] = 1
        self.post("scans",batch)
        self.post("scans",batch,409)
        self.assertEqual(self.stock(1),start-2)
        batch.update(reference="check-002",direction="in")
        self.post("scans",batch)
        self.assertEqual(self.stock(1),start)
