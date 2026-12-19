"""Account lifecycle, role checks and trade approvals."""
import hashlib
import hmac
import os
import secrets
import time
from datetime import datetime, timezone, timedelta
from fastapi import HTTPException

ROLES = dict(admin="管理员", manager="业务主管", operator="业务员", finance="财务", hr="人事")
HR = {"employees", "attendance", "salaries", "payroll", "payactions"}


def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT UNIQUE COLLATE NOCASE,
               role TEXT,enabled INTEGER,password TEXT)""")
    db.execute("INSERT OR IGNORE INTO users VALUES(1,'admin','admin',1,NULL)")
    if "user_id" not in {r[1] for r in db.execute("PRAGMA table_info(sessions)")}:
        db.execute("DELETE FROM sessions")
        db.execute("ALTER TABLE sessions ADD COLUMN user_id INTEGER REFERENCES users")
    db.execute("CREATE TABLE IF NOT EXISTS config(id INTEGER PRIMARY KEY, approvals INTEGER)")
    db.execute("INSERT OR IGNORE INTO config VALUES(1,1)")
    db.execute("""CREATE TABLE IF NOT EXISTS audits(id INTEGER PRIMARY KEY,username TEXT,
               action TEXT,detail TEXT,created_at TEXT)""")
    for table in ("sales","purchases"):
        if "approval" not in {r[1] for r in db.execute(f"PRAGMA table_info({table})")}:
            for col in ("creator","reviewer","review_note","approval"):
                default = "已批准" if col == "approval" else ""
                db.execute(f"ALTER TABLE {table} ADD COLUMN {col} TEXT DEFAULT '{default}'")


LABELS = dict(users="用户", sales="销售单", purchases="采购单", products="商品",
              returns="退货单", counts="盘点单", payments="收付款", employees="员工",
              attendance="考勤", salaries="薪资设置", payroll="工资单", payactions="工资单",
              barcodes="商品条码", scans="扫码批次", movements="库存流水", production="生产工单",
              boms="物料清单", warehouses="仓库", transfers="调拨单", customers="客户",
              suppliers="供应商", categories="商品分类")


def log(db, user, action, detail=""):
    key, sep, number = detail.partition(" #")
    if sep:
        detail = LABELS.get(key, key) + sep + number
    ts = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")
    db.execute("INSERT INTO audits VALUES(NULL,?,?,?,?)",(user["username"],action,detail,ts))


def digest(password, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + ":" + hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt),600000).hex()


def login(db, form):
    u = db.execute("SELECT * FROM users WHERE username=?", (form.username,)).fetchone()
    if u and u["enabled"]:
        admin = u["role"] == "admin"
        expected = os.getenv("ERP_PASSWORD","admin") if admin else u["password"]
        given = form.password if admin else digest(form.password,expected.split(":")[0])
        if hmac.compare_digest(expected.encode(),given.encode()):
            token = secrets.token_urlsafe(32)
            db.execute("DELETE FROM sessions WHERE expires<=?",(time.time(),))
            db.execute("INSERT INTO sessions VALUES(?,?,?)",(token,time.time()+43200,u["id"]))
            log(db,u,"登录")
            return token
    log(db,{"username":form.username[:40]},"登录失败")


def current(db,token):
    u = db.execute("""SELECT u.id,username,role FROM sessions s JOIN users u ON s.user_id=u.id
                   WHERE token=? AND expires>? AND enabled=1""",(token,time.time())).fetchone()
    if not u:
        raise HTTPException(401,"请重新登录")
    return dict(u)


def require(user,*roles):
    if user["role"] not in ("admin",*roles):
        raise HTTPException(403,"当前角色无此权限")


def permission(user,table):
    if table in HR:
        require(user,"hr")
    elif table in ("settings","users"):
        require(user)
    elif table == "payments":
        require(user,"manager","finance")
    else:
        require(user,"manager","operator")


def account(db,data,key=None):
    username = data.get("username","")
    role = data.get("role")
    password = data.get("password")
    enabled = data.get("enabled",True)
    if role not in ("operator","hr","manager","finance") or not isinstance(enabled,bool):
        raise HTTPException(422,"角色或状态无效")
    if not key or password:
        if not isinstance(password,str) or not 8 <= len(password) <= 128:
            raise HTTPException(422,"密码须为 8 至 128 个字符")
    if key:
        if not db.execute("UPDATE users SET role=?,enabled=? WHERE id=? AND role!='admin'",(role,enabled,key)).rowcount:
            raise HTTPException(409,"用户不存在或为系统管理员")
        if password:
            db.execute("UPDATE users SET password=? WHERE id=?",(digest(password),key))
        db.execute("DELETE FROM sessions WHERE user_id=?",(key,))
        return key
    if not isinstance(username,str) or not 2 <= len(username.strip()) <= 40:
        raise HTTPException(422,"用户名须为 2 至 40 个字符")
    return db.execute("INSERT INTO users VALUES(NULL,?,?,?,?)",(username.strip(),role,enabled,digest(password))).lastrowid


def enabled(db):
    return bool(db.execute("SELECT approvals FROM config WHERE id=1").fetchone()[0])


def enrich(db,result,user):
    role = user["role"]
    result.update(me=user,roles=[dict(id=k,name=v) for k,v in ROLES.items()],users=[],audits=[],approval_enabled=enabled(db))
    if role == "admin":
        result["users"] = [dict(dict(r),enabled=bool(r["enabled"])) for r in db.execute("SELECT id,username,role,enabled FROM users ORDER BY id")]
    if role in ("admin","manager"):
        result["audits"] = [dict(r) for r in db.execute("SELECT * FROM audits ORDER BY id DESC LIMIT 500")]
    if role == "hr":
        for k in result.keys() - HR - {"roles","me","approval_enabled"}:
            result[k] = []
    if role not in ("admin","hr"):
        for k in HR:
            result[k] = []
    if role == "finance":
        for k in result.keys() - {"roles","me","approval_enabled","payments","sales","purchases",
                                  "warehouses","customers","suppliers","products"}:
            result[k] = []
        for table in ("customers","suppliers","products","warehouses"):
            result[table] = [dict(id=r["id"],name=r["name"]) for r in result[table]]
        for table in ("sales","purchases"):
            result[table] = [r for r in result[table] if "due_cents" in r]
    if role == "operator":
        result["payments"] = []
        for table in ("sales","purchases"):
            for item in result[table]:
                item.pop("paid_cents",None)
                item.pop("due_cents",None)


def review(db,user,table,key,action,body):
    require(user,"manager")
    if table not in ("sales","purchases"):
        raise HTTPException(404,"不支持审批")
    row = db.execute(f"SELECT * FROM {table} WHERE id=?",(key,)).fetchone()
    if not row or row["approval"]!="待审批" or row["status"]=="已取消":
        raise HTTPException(409,"该订单不在待审批状态")
    if user["username"]==row["creator"] and user["role"]!="admin":
        raise HTTPException(403,"主管不能审批自己的订单")
    note = body.get("note","")
    if not isinstance(note,str) or len(note)>300:
        raise HTTPException(422,"审批意见最多 300 字")
    status = "已批准" if action=="approve" else "已驳回"
    db.execute(f"UPDATE {table} SET approval=?,reviewer=?,review_note=? WHERE id=?",
               (status,user["username"],note,key))
