import unittest
import test_main


class AccessTests(unittest.TestCase):
    setUp = test_main.ERPTests.setUp
    post = test_main.ERPTests.post
    state = test_main.ERPTests.state

    def user(self,role):
        uid = self.post("users",dict(username=role,password="example_123",role=role))
        result = self.client.post("/api/login",json=dict(username=role,password="example_123")).json()
        return uid, {"Authorization": "Bearer " + result["token"]}

    def test_roles_and_revocation(self):
        uid, operator = self.user("operator")
        for role in ("manager","finance","hr"):
            _, headers = self.user(role)
            state = self.client.get("/api/state",headers=headers).json()
            self.assertEqual(state["me"]["role"],role)
            self.assertFalse(state["users"])
            self.assertFalse(state["sales"] if role=="hr" else state["employees"])
            self.assertEqual(self.client.post("/api/users",headers=headers,json={}).status_code,403)
        state = self.client.get("/api/state",headers=operator).json()
        self.assertNotIn("due_cents",state["sales"][0])
        self.assertEqual(self.client.get("/api/excel/finance",headers=operator).status_code,403)
        for path in ("employees","payments","payroll","settings","users/1/update"):
            self.assertEqual(self.client.post("/api/"+path,headers=operator,json={}).status_code,403)
        self.post(f"users/{uid}/update",dict(role="operator",enabled=False))
        self.assertEqual(self.client.get("/api/state",headers=operator).status_code,401)
        self.assertNotIn("example_123",str(self.state()))

    def test_approval(self):
        _, manager = self.user("manager")
        self.post("settings",dict(approval_enabled=True))
        payload = dict(partner_id=1,product_id=1,qty=1,price=3)
        key = self.client.post("/api/sales",headers=manager,json=payload).json()["id"]
        self.post(f"sales/{key}/ship",code=409)
        self.assertEqual(self.client.post(f"/api/sales/{key}/approve",headers=manager).status_code,403)
        self.post(f"sales/{key}/approve",dict(note="核准"))
        self.post(f"sales/{key}/reject",code=409)
        self.post(f"sales/{key}/ship")
        po = self.post("purchases",payload)
        self.post(f"purchases/{po}/reject")
        self.post(f"purchases/{po}/receive",code=409)
        self.post(f"purchases/{po}/cancel")
        self.assertEqual(self.state()["audits"][0]["action"],"取消")
