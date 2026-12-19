import unittest
from io import BytesIO

from openpyxl import load_workbook
import test_main


class ExcelTests(unittest.TestCase):
    setUp = test_main.ERPTests.setUp
    state = test_main.ERPTests.state

    def test_excel(self):
        for kind in ("inventory", "orders", "finance", "template"):
            data = self.client.get("/api/excel/" + kind)
            self.assertEqual(data.status_code, 200)
            book = load_workbook(BytesIO(data.content))
            self.assertTrue(book.active.max_column > 1)
            if kind == "finance":
                self.assertGreater(book.active.max_row, 1)
        original = self.state()
        wh = original["warehouses"][0]
        book.active.append(["001", "测试配件", "个", None, wh["name"], 20, 2])

        def upload(preview):
            buf = BytesIO()
            book.save(buf)
            return self.client.post("/api/excel/import", params={"preview":preview}, content=buf.getvalue())

        self.assertEqual(upload(True).json()["count"], 1)
        self.assertEqual(self.state(), original)
        self.assertEqual(upload(False).status_code, 200)
        after = self.state()
        self.assertEqual(after["products"][0]["sku"], "001")
        self.assertEqual(after["movements"][0]["warehouse_id"], wh["id"])
        book.active["A2"] = "002"
        book.active.append(["001","同名", "个", None, wh["name"], 1, 2])
        self.assertEqual(upload(False).status_code, 409)
        self.assertEqual(self.state(), after)
        self.assertEqual(self.client.post("/api/excel/import", content=b"invalid").status_code, 422)
