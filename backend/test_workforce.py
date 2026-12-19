import unittest

import test_main


class WorkforceTests(unittest.TestCase):
    setUp = test_main.ERPTests.setUp
    state = test_main.ERPTests.state
    post = test_main.ERPTests.post

    def test_payroll_cycle(self):
        month = dict(employee_id=1, month="2025-02")
        record = dict(**month, scheduled=22, worked=21, leave=1, overtime=6)
        self.post("payroll", month, 422)
        self.post("attendance", {**record, "scheduled":29}, 422)
        self.post("attendance", {**record, "worked":22}, 422)
        self.post("attendance", record)
        self.post("salaries", dict(employee_id=1,base=800000,rate=5000))
        self.post("payroll", dict(**month,deduction=900000), 422)
        draft = self.post("payroll", month)
        self.post("payactions", dict(id=draft,action="withdraw"))
        self.assertFalse(self.state()["payroll"])
        self.post("attendance", record)
        key = self.post("payroll", dict(**month,bonus=20000,deduction=10000))
        self.post("payroll", month,409)
        self.post("attendance",record,409)
        self.post("salaries", dict(employee_id=1,base=900000,rate=6000))
        self.post("payactions", dict(id=key,action="pay"),409)
        self.post("payactions", dict(id=key,action="confirm"))
        self.post("payactions", dict(id=key,action="withdraw"),409)
        self.post("payactions", dict(id=key,action="pay"))
        self.post("payactions", dict(id=key,action="pay"),409)
        slip = self.state()["payroll"][0]
        self.assertEqual(slip["total"],803636)
        self.assertEqual(slip["base"],800000)
        self.assertEqual(slip["status"],"已发放")
        self.assertTrue(slip["paid_at"])
