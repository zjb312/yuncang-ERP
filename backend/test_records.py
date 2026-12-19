import unittest
import test_main


class RecordTests(unittest.TestCase):
    setUp = test_main.ERPTests.setUp
    post = test_main.ERPTests.post
    state = test_main.ERPTests.state

    def test_edit_conflict_and_protected_fields(self):
        product = self.state()["products"][0]
        before = {k:product[k] for k in ("name","min_stock","category_id")}
        payload = dict(id=product["id"],before=before,after=dict(before,min_stock=12,name="新名称"))
        self.post("records/products",payload)
        self.post("records/products",payload,409)
        payload["after"]["stock"] = 100
        self.post("records/products",payload,422)
        updated = self.state()["products"][0]
        self.assertEqual(updated["stock"],product["stock"])
        self.assertEqual(updated["min_stock"],12)
        self.assertEqual(updated["name"],"新名称")

    def test_partner(self):
        row = self.state()["customers"][0]
        before = {k:row[k] for k in ("name","phone","contact")}
        self.post("records/customers",dict(id=row["id"],before=before,after=dict(before,phone="01012345678")))
        self.assertEqual(self.state()["customers"][0]["phone"],"01012345678")
        self.assertNotIn("01012345678",str(self.state()["audits"]))
