import json
import os
import access, barcode, workforce, reservations
import sqlite3
from contextlib import asynccontextmanager, contextmanager, closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal
from decimal import Decimal

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

DB = Path(os.getenv("DB_PATH", Path(__file__).parent / "data/erp.db"))
ORDERS = {"sales": ("SO", "待发货"), "purchases": ("PO", "待入库"), "production": ("MO", "待生产")}


def now():
    return datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")


@contextmanager
def database(write=True):
    with closing(sqlite3.connect(DB, timeout=10)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db


TRADES = ("sales", "purchases")


def upgrade(db):
    for table, columns in {
        "counts": """warehouse_id INTEGER NOT NULL REFERENCES warehouses,
                     product_id INTEGER NOT NULL REFERENCES products, expected INTEGER, actual INTEGER""",
        "returns": """kind TEXT NOT NULL, order_id INTEGER NOT NULL, product_id INTEGER REFERENCES products,
                      qty INTEGER, warehouse_id INTEGER REFERENCES warehouses, cents INTEGER NOT NULL""",
        "payments": "kind TEXT NOT NULL, order_id INTEGER NOT NULL, cents INTEGER NOT NULL",
    }.items():
        db.execute(f"""CREATE TABLE IF NOT EXISTS {table}(id INTEGER PRIMARY KEY, no TEXT UNIQUE,
                      created_at TEXT, reason TEXT, {columns})""")
        if table != "counts":
            db.execute(f"CREATE INDEX IF NOT EXISTS {table}_order ON {table}(kind, order_id)")
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='stocks'").fetchone():
        return
    for table in ("warehouses", "categories"):
        db.execute(f"CREATE TABLE {table}(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL COLLATE NOCASE)")
    db.execute("INSERT INTO warehouses VALUES(1,'主仓')")
    db.execute("ALTER TABLE products ADD COLUMN category_id INTEGER REFERENCES categories")
    for table in (*ORDERS, "movements"):
        db.execute(f"ALTER TABLE {table} ADD COLUMN warehouse_id INTEGER REFERENCES warehouses")
        db.execute(f"UPDATE {table} SET warehouse_id=1")
    db.execute("""CREATE TABLE stocks(warehouse_id INTEGER NOT NULL REFERENCES warehouses,
                product_id INTEGER NOT NULL REFERENCES products, qty INTEGER NOT NULL CHECK(qty>=0),
                PRIMARY KEY(warehouse_id, product_id))""")
    db.execute("INSERT INTO stocks SELECT 1, id, stock FROM products")
    db.execute("""CREATE TABLE transfers(id INTEGER PRIMARY KEY, no TEXT UNIQUE, created_at TEXT,
                from_id INTEGER REFERENCES warehouses, to_id INTEGER REFERENCES warehouses,
                product_id INTEGER REFERENCES products, qty INTEGER CHECK(qty>0), CHECK(from_id<>to_id))""")
    db.execute("CREATE TABLE boms(id INTEGER PRIMARY KEY, product_id INTEGER REFERENCES products)")
    db.execute("ALTER TABLE production ADD COLUMN bom_id INTEGER REFERENCES boms")
    for table in ("boms", "production"):
        db.execute(f"""CREATE TABLE {table}_items(id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES {table},
                    material_id INTEGER REFERENCES products, qty INTEGER CHECK(qty>0),
                    UNIQUE(parent_id, material_id))""")
    db.execute("INSERT INTO production_items(parent_id,material_id,qty) SELECT id,material_id,material_qty FROM production")


def init_extensions(db):
    access.init(db)
    reservations.init(db)
    barcode.init(db)
    workforce.init(db)
    db.execute("""CREATE TABLE IF NOT EXISTS fulfillments(
        id INTEGER PRIMARY KEY, kind TEXT NOT NULL, order_id INTEGER NOT NULL,
        reference TEXT UNIQUE, created_at TEXT NOT NULL, username TEXT NOT NULL,
        note TEXT NOT NULL, items TEXT NOT NULL)""")
    db.execute("CREATE INDEX IF NOT EXISTS batch_order ON fulfillments(kind,order_id)")


def initialize():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, expires REAL)")
        # Keep line one on the original V1 order for compatibility.
        for table in TRADES:
            db.execute(f"""CREATE TABLE IF NOT EXISTS {table}_extras(
                id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES {table},
                product_id INTEGER NOT NULL REFERENCES products,
                qty INTEGER NOT NULL CHECK(qty>0), price REAL NOT NULL CHECK(price>=0),
                UNIQUE(order_id, product_id))""")
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='products'").fetchone():
            upgrade(db)
            init_extensions(db)
            return
        db.execute("""CREATE TABLE products(id INTEGER PRIMARY KEY, sku TEXT UNIQUE COLLATE NOCASE,
                    name TEXT, unit TEXT, stock INTEGER CHECK(stock>=0), min_stock INTEGER)""")
        db.execute("""CREATE TABLE movements(id INTEGER PRIMARY KEY, product_id INTEGER REFERENCES products,
                    qty INTEGER, reason TEXT, balance INTEGER, created_at TEXT)""")
        db.execute("CREATE TABLE employees(id INTEGER PRIMARY KEY,name TEXT,department TEXT,position TEXT,phone TEXT)")
        for table in ("customers", "suppliers"):
            db.execute(f"CREATE TABLE {table}(id INTEGER PRIMARY KEY,name TEXT,contact TEXT,phone TEXT)")
        for table in ORDERS:
            if table == "production":
                extra = "material_id INTEGER REFERENCES products,material_qty INTEGER"
            else:
                partner = "customers" if table == "sales" else "suppliers"
                extra = f"partner_id INTEGER REFERENCES {partner},price REAL"
            db.execute(f"""CREATE TABLE {table}(id INTEGER PRIMARY KEY,no TEXT UNIQUE,status TEXT,created_at TEXT,
                        product_id INTEGER REFERENCES products,qty INTEGER,{extra})""")
        upgrade(db)
        init_extensions(db)
        seed(db)


@asynccontextmanager
async def lifespan(app):
    initialize()
    yield


app = FastAPI(lifespan=lifespan)


@app.exception_handler(RequestValidationError)
@app.exception_handler(ValidationError)
def invalid(request, exc):
    return JSONResponse({"detail": "请检查必填项、数量和价格格式"}, status_code=422)


@app.exception_handler(sqlite3.IntegrityError)
def conflict(request, exc):
    return JSONResponse({"detail": "名称或编码重复，或关联记录不存在"}, status_code=409)


class Form(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_max_length=120, extra="forbid")


Required = Annotated[str, Field(min_length=1)]
Positive = Annotated[int, Field(gt=0, le=10**9)]


class Login(BaseModel):
    username: str
    password: str


class Named(Form):
    name: Required


class Category(Form):
    category_id: Positive | None


class Product(Form):
    category_id: Positive | None = None
    warehouse_id: Positive = 1
    sku: Required
    name: Required
    unit: Required
    stock: int = Field(default=0, ge=0, le=10**9)
    min_stock: int = Field(default=0, ge=0, le=10**9)


class Partner(Form):
    name: Required
    contact: str = ""
    phone: str = ""


class Employee(Form):
    name: Required
    department: Required
    position: Required
    phone: str = ""


class Order(Form):
    product_id: Positive
    qty: Positive


class Delivery(Form):
    items: list[Order] = Field(min_length=1, max_length=100)
    reference: str = Field(pattern=r"^[a-zA-Z0-9-]{8,64}$")
    note: str = Field(default="", max_length=300)


class Line(Order):
    price: float = Field(ge=0, le=10**9, multiple_of=0.01)


class Transfer(Order):
    from_id: Positive
    to_id: Positive


class Material(Form):
    material_id: Positive
    qty: Positive


class Bom(Form):
    product_id: Positive
    items: list[Material] = Field(min_length=1, max_length=100)


class BomOrder(Form):
    bom_id: Positive
    qty: Positive
    warehouse_id: Positive = 1


class Trade(Form):
    warehouse_id: Positive = 1
    partner_id: Positive
    items: list[Line] = Field(min_length=1, max_length=100)


class Production(Order):
    warehouse_id: Positive = 1
    material_id: Positive
    material_qty: Positive


class Movement(Form):
    warehouse_id: Positive = 1
    product_id: Positive
    qty: int = Field(ge=-10**9, le=10**9)
    reason: Required


class Count(Form):
    warehouse_id: Positive
    product_id: Positive
    expected: int = Field(ge=0, le=2**53-1)
    actual: int = Field(ge=0, le=10**9)
    reason: str = ""


class Reference(Form):
    kind: Literal["sales", "purchases"]
    order_id: Positive
    reason: str = ""


class RefundGoods(Reference):
    product_id: Positive
    qty: Positive


class Payment(Reference):
    cents: int = Field(strict=True, ge=-(2**53-1), le=2**53-1)


FORMS = dict(counts=Count, returns=RefundGoods, payments=Payment, categories=Named, warehouses=Named, transfers=Transfer, boms=Bom,
             products=Product, customers=Partner, suppliers=Partner, employees=Employee,
             sales=Trade, purchases=Trade, production=Production, movements=Movement)


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/login")
def login(form: Login):
    with database() as db:
        token = access.login(db,form)
    if not token:
        raise HTTPException(401,"账号或密码错误")
    return {"token":token}


def authorize(authorization: str = Header("")):
    token = authorization.removeprefix("Bearer ") if authorization.startswith("Bearer ") else ""
    with database(False) as db:
        access.current(db,token)
    return token


@app.post("/api/logout")
def logout(token=Depends(authorize)):
    with database() as db:
        access.log(db,access.current(db,token),"退出登录")
        db.execute("DELETE FROM sessions WHERE token=?", (token,))
    return {"ok": True}


def line_cents(line):
    return int(Decimal(str(line["price"])) * 100) * line["qty"]


def enrich_orders(db, kind, rows, key=None):
    orders = {o["id"]: o for o in rows}
    for order in rows:
        order["items"] = [{k: order[k] for k in ("product_id", "qty", "price")}]
    where, args = (" WHERE order_id=?", (key,)) if key else ("", ())
    for row in db.execute(f"SELECT order_id, product_id, qty, price FROM {kind}_extras{where} ORDER BY id", args):
        item = dict(row)
        orders[item.pop("order_id")]["items"].append(item)
    where += " AND kind=?" if key else " WHERE kind=?"
    fulfilled = {}
    for order in rows:
        order["fulfillments"] = []
    for r in db.execute(f"SELECT id,order_id,created_at,username,note,items FROM fulfillments{where} ORDER BY id", (*args,kind)):
        batch = dict(r)
        oid = batch.pop("order_id")
        batch["no"] = f"FL{r['id']:06d}"
        batch["items"] = json.loads(batch["items"])
        orders[oid]["fulfillments"].append(batch)
        for item in batch["items"]:
            pair = oid, item["product_id"]
            fulfilled[pair] = fulfilled.get(pair,0) + item["qty"]
    returned = {(r[0], r[1]): r[2] for r in db.execute(
        f"SELECT order_id,product_id,SUM(qty) FROM returns{where} GROUP BY order_id,product_id", (*args, kind))}
    paid = dict(db.execute(f"SELECT order_id,SUM(cents) FROM payments{where} GROUP BY order_id", (*args, kind)))
    for order in rows:
        # Older completed orders have no batch history. Do not replay stock changes.
        legacy = not order["fulfillments"] and order["status"] in ("已发货", "已入库")
        total = credit = 0
        for line in order["items"]:
            line["returned_qty"] = returned.get((order["id"], line["product_id"]), 0)
            line["fulfilled_qty"] = line["qty"] if legacy else fulfilled.get((order["id"],line["product_id"]),0)
            total += line_cents(dict(line,qty=line["fulfilled_qty"]))
            credit += line_cents(dict(line, qty=line["returned_qty"]))
        if not legacy and not order["fulfillments"]:
            continue
        settled = paid.get(order["id"], 0)
        order.update(total_cents=total, returned_cents=credit, paid_cents=settled,
                     due_cents=total-credit-settled)


@app.get("/api/state")
def state(token=Depends(authorize)):
    with database(False) as db:
        result = {t: [dict(r) for r in db.execute(f"SELECT * FROM {t} ORDER BY id DESC")] for t in FORMS}
        for table in TRADES:
            enrich_orders(db, table, result[table])
        result["stocks"] = [dict(r) for r in db.execute("SELECT * FROM stocks ORDER BY warehouse_id,product_id")]
        for table in ("production", "boms"):
            by_id = {r["id"]: r for r in result[table]}
            for r in by_id.values():
                r["items"] = []
            for row in db.execute(f"SELECT parent_id,material_id,qty FROM {table}_items ORDER BY id"):
                by_id[row[0]]["items"].append(dict(material_id=row[1], qty=row[2]))
        reservations.enrich(db,result)
        workforce.enrich(db,result)
        barcode.enrich(db,result)
        access.enrich(db,result,access.current(db,token))
        return result


def move(db, product_id, qty, reason, warehouse_id=1):
    if not qty:
        raise HTTPException(422, "调整数量不能为零")
    if qty < 0 and -qty > reservations.available(db, warehouse_id, product_id):
        raise HTTPException(409, "本仓可用库存不足，请核对实物和订单预留")
    db.execute("INSERT OR IGNORE INTO stocks VALUES(?,?,0)", (warehouse_id, product_id))
    row = db.execute("""UPDATE stocks SET qty=qty+? WHERE warehouse_id=? AND product_id=? AND qty+?>=0
                        RETURNING qty""", (qty, warehouse_id, product_id, qty)).fetchone()
    if not row:
        raise HTTPException(409, "所选仓库库存不足")
    db.execute("UPDATE products SET stock=stock+? WHERE id=?", (qty, product_id))
    return db.execute("INSERT INTO movements VALUES(NULL,?,?,?,?,?,?)",
                      (product_id, qty, reason, row[0], now(), warehouse_id)).lastrowid


def expand_bom(db, data):
    order = BomOrder.model_validate(data)
    bom = db.execute("SELECT product_id FROM boms WHERE id=?", (order.bom_id,)).fetchone()
    if not bom:
        raise HTTPException(404, "物料清单不存在")
    items = [dict(material_id=r[0], qty=r[1]*order.qty) for r in db.execute(
        "SELECT material_id,qty FROM boms_items WHERE parent_id=? ORDER BY id", (order.bom_id,))]
    if any(item["qty"] > 10**9 for item in items):
        raise HTTPException(422, "总耗料超出数量上限")
    return dict(**order.model_dump(), product_id=bom[0], material_id=items[0]["material_id"],
                material_qty=items[0]["qty"]), items


def post_document(db, table, values):
    prefix = {"counts": "CT", "returns": "RT", "payments": "PM"}[table]
    seq = db.execute(f"SELECT COALESCE(MAX(id),0)+1 FROM {table}").fetchone()[0]
    values.update(no=f"{prefix}{seq:06d}", created_at=now())
    if table == "counts":
        pid, wh = values["product_id"], values["warehouse_id"]
        stock = db.execute("SELECT qty FROM stocks WHERE product_id=? AND warehouse_id=?", (pid, wh)).fetchone()
        if (stock[0] if stock else 0) != values["expected"]:
            raise HTTPException(409, "账面库存已变化，请刷新后重新盘点")
        delta = values["actual"] - values["expected"]
        if delta:
            move(db, pid, delta, "库存盘点 " + values["no"], wh)
        return
    kind, key = values["kind"], values["order_id"]
    row = db.execute(f"SELECT * FROM {kind} WHERE id=?", (key,)).fetchone()
    if not row or row["status"] not in ("已发货", "已入库", "部分发货", "部分入库"):
        raise HTTPException(409, "仅已发货或已入库的单据可以退货或结算")
    order = dict(row)
    enrich_orders(db, kind, [order], key)
    if table == "payments":
        cents, due = values["cents"], order["due_cents"]
        if not (0 < cents <= due or due <= cents < 0):
            raise HTTPException(409, "金额必须与待结算方向一致且不超过未结余额")
        return
    pid, qty = values["product_id"], values["qty"]
    line = next((item for item in order["items"] if item["product_id"] == pid), None)
    if not line or qty > line["fulfilled_qty"] - line["returned_qty"]:
        raise HTTPException(409, "商品不属于原单或超过可退数量")
    values.update(warehouse_id=order["warehouse_id"], cents=line_cents(dict(line, qty=qty)))
    label = "销售退货" if kind == "sales" else "采购退货"
    move(db, pid, qty if kind == "sales" else -qty, f"{label} {values['no']} {order['no']}", order["warehouse_id"])


def insert(db, table, data):
    if table not in FORMS:
        raise HTTPException(404, "未知模块")
    if table in TRADES and "items" not in data:
        data = {"partner_id": data.get("partner_id"), "warehouse_id": data.get("warehouse_id", 1),
                "items": [{k: v for k, v in data.items() if k not in ("partner_id", "warehouse_id")}]}
    if table == "production" and "bom_id" in data:
        values, items = expand_bom(db, data)
    else:
        values = FORMS[table].model_validate(data).model_dump()
        if table == "production":
            items = [dict(material_id=values["material_id"], qty=values["material_qty"])]
    if table in ("counts", "payments", "returns"):
        post_document(db, table, values)
    if table == "boms":
        items = values.pop("items")
        ids = {item["material_id"] for item in items}
        if len(ids) != len(items) or values["product_id"] in ids:
            raise HTTPException(422, "原料不可重复或与成品相同")
    if table == "transfers":
        if values["from_id"] == values["to_id"]:
            raise HTTPException(422, "调出仓与调入仓不能相同")
        number = db.execute("SELECT COALESCE(MAX(id),0)+1 FROM transfers").fetchone()[0]
        values.update(no=f"TR{number:06d}", created_at=now())
    if table in TRADES:
        items = values.pop("items")
        if sum(map(line_cents, items)) > 2**53-1:
            raise HTTPException(422, "订单总金额超过可精确显示的范围")
        if len({x["product_id"] for x in items}) != len(items):
            raise HTTPException(422, "同一商品请合并数量后再保存")
        values.update(items[0])
    if table == "movements":
        return move(db, **values)
    if table == "production" and values["product_id"] == values["material_id"]:
        raise HTTPException(422, "原料和成品不能相同")
    if table in ORDERS:
        prefix, status = ORDERS[table]
        number = db.execute(f"SELECT COALESCE(MAX(id),0)+1 FROM {table}").fetchone()[0]
        values.update(no=f"{prefix}{now()[:10].replace('-', '')}{number:04d}", status=status, created_at=now())
    if table == "products":
        warehouse = values.pop("warehouse_id")
        if not db.execute("SELECT 1 FROM warehouses WHERE id=?", (warehouse,)).fetchone():
            raise HTTPException(422, "仓库不存在")
        opening = values["stock"]
        values["stock"] = 0
    columns = ",".join(values)
    marks = ",".join("?" for _ in values)
    key = db.execute(f"INSERT INTO {table} ({columns}) VALUES ({marks})", tuple(values.values())).lastrowid
    if table in TRADES:
        db.executemany(f"INSERT INTO {table}_extras(order_id, product_id, qty, price) VALUES(?,?,?,?)",
                       [(key, x["product_id"], x["qty"], x["price"]) for x in items[1:]])
    if table in ("production", "boms"):
        db.executemany(f"INSERT INTO {table}_items(parent_id,material_id,qty) VALUES(?,?,?)",
                       [(key, x["material_id"], x["qty"]) for x in items])
    if table == "transfers":
        for field, sign, label in (("from_id", -1, "调拨出库"), ("to_id", 1, "调拨入库")):
            move(db, values["product_id"], sign*values["qty"], f"{label} {values['no']}", values[field])
    if table == "products" and opening:
        move(db, key, opening, "期初库存", warehouse)
    return key


@app.post("/api/{table}")
def create(table: str, data: dict, token=Depends(authorize)):
    with database() as db:
        user = access.current(db,token)
        access.permission(user,table)
        if table == "users":
            key = access.account(db,data)
        elif table == "settings":
            enabled = data.get("approval_enabled")
            if not isinstance(enabled,bool):
                raise HTTPException(422,"请选择审批状态")
            db.execute("UPDATE config SET approvals=? WHERE id=1",(enabled,))
            key = 1
        elif table in access.HR - {"employees"}:
            key = workforce.submit(db,table,data)
        elif table in ("barcodes","scans"):
            key = barcode.submit(db,table,data,move)
        else:
            key = insert(db, table, data)
            if table in TRADES:
                approval = "待审批" if access.enabled(db) else "已批准"
                db.execute(f"UPDATE {table} SET creator=?,approval=? WHERE id=?",(user["username"],approval,key))
        detail = ("启用审批" if enabled else "关闭审批") if table=="settings" else f"{table} #{key}"
        operation = {"settings":"设置","barcodes":"绑定条码","salaries":"设置薪资","attendance":"登记考勤"}.get(table,"新增")
        if table == "payactions":
            operation = {"confirm":"确认工资","withdraw":"撤回工资","pay":"登记发放"}[data["action"]]
        access.log(db,user,operation,detail)
        return {"id":key}


def deliver(db, table, order, data, username):
    sale = table == "sales"
    partial, completed = ("部分发货","已发货") if sale else ("部分入库","已入库")
    if order["approval"] != "已批准" or order["status"] not in (ORDERS[table][1], partial):
        raise HTTPException(409, "请核对订单审批与履约状态")
    key = order["id"]
    enrich_orders(db,table,[order],key)
    left = {i["product_id"]:i["qty"]-i["fulfilled_qty"] for i in order["items"]}
    note, reference = "", None
    if data:
        batch = Delivery.model_validate(data)
        note, reference = batch.note, batch.reference
        if db.execute("SELECT 1 FROM fulfillments WHERE reference=?", (reference,)).fetchone():
            raise HTTPException(409,"该批次已登记，请刷新核对")
        items = [i.model_dump() for i in batch.items]
        if len({i["product_id"] for i in items}) != len(items):
            raise HTTPException(422,"同一商品请合并数量")
    else:
        items = [dict(product_id=pid,qty=qty) for pid,qty in left.items() if qty]
    for item in items:
        pid, qty = item["product_id"], item["qty"]
        if left.get(pid,0) < qty:
            raise HTTPException(409,"商品不属于原单或超过剩余可履约数量")
        left[pid] -= qty
    batch_id = db.execute("""INSERT INTO fulfillments(kind,order_id,reference,created_at,username,note,items)
        VALUES(?,?,?,?,?,?,?)""", (table,key,reference,now(),username,note,json.dumps(items))).lastrowid
    if sale:
        reservations.adjust(db,order,"ship",items,username,now())
    label = "销售出库" if sale else "采购入库"
    for item in items:
        move(db,item["product_id"],-item["qty"] if sale else item["qty"],
             f"{label} {order['no']} FL{batch_id:06d}",order["warehouse_id"])
    db.execute(f"UPDATE {table} SET status=? WHERE id=?", (partial if any(left.values()) else completed,key))


def transition(db, table, key, action, data=None, username="系统"):
    if table not in ORDERS:
        raise HTTPException(404, "未知模块")
    order = db.execute(f"SELECT * FROM {table} WHERE id=?", (key,)).fetchone()
    if not order:
        raise HTTPException(404, "单据不存在")
    if (table,action) in (("sales","ship"),("purchases","receive")):
        return deliver(db,table,dict(order),data,username)
    if table=="sales" and action in ("reserve","pick","release","cancel"):
        sale = dict(order)
        enrich_orders(db,table,[sale],key)
        reservations.adjust(db,sale,action,data or {},username,now())
        if action!="cancel":
            return
    if action == "cancel" and order["status"] == ORDERS[table][1]:
        status = "已取消"
    else:
        rules = {
            ("production", "待生产", "start"): ("生产中", -1, "生产领料"),
            ("production", "生产中", "finish"): ("已完工", 1, "完工入库"),
        }
        rule = rules.get((table, order["status"], action))
        if not rule:
            raise HTTPException(409, "当前单据状态不允许此操作")
        status, sign, label = rule
        lines = [(order["product_id"], order["qty"])]
        if action == "start":
            lines = db.execute("SELECT material_id,qty FROM production_items WHERE parent_id=? ORDER BY id", (key,))
        for product_id, quantity in lines:
            move(db, product_id, sign * quantity, f"{label} {order['no']}", order["warehouse_id"])
    db.execute(f"UPDATE {table} SET status=? WHERE id=?", (status, key))


@app.post("/api/products/{key}/categorize")
def categorize(key: Positive, data: Category, token=Depends(authorize)):
    with database() as db:
        user = access.current(db,token)
        access.permission(user,"products")
        access.log(db,user,"变更分类",f"products #{key}")
        if not db.execute("UPDATE products SET category_id=? WHERE id=?", (data.category_id, key)).rowcount:
            raise HTTPException(404, "商品不存在")
    return {"id": key}


@app.post("/api/{table}/{key}/{action}")
def act(table: str, key: Positive, action: str, data: dict | None = None, token=Depends(authorize)):
    with database() as db:
        user = access.current(db,token)
        if table=="users" and action=="update":
            access.require(user)
            access.account(db,data or {},key)
        elif action in ("approve","reject"):
            access.review(db,user,table,key,action,data or {})
        else:
            access.permission(user,table)
            if table in TRADES and action in ("ship","receive"):
                row = db.execute(f"SELECT approval FROM {table} WHERE id=?",(key,)).fetchone()
                if row and row[0] != "已批准":
                    raise HTTPException(409,"订单尚未批准")
            transition(db, table, key, action, data, user["username"])
        labels = dict(reserve="预留库存",release="释放库存",pick="确认拣货",approve="批准",reject="驳回",update="更新用户",cancel="取消",ship="发货",receive="入库",start="开工",finish="完工")
        access.log(db,user,labels.get(action,action),f"{table} #{key}")
    return {"id": key}


def seed(db):
    for i, (name, unit, stock, minimum) in enumerate([
        ("铝合金板材", "张", 380, 100), ("不锈钢螺钉", "盒", 15, 30),
        ("防滑硅胶垫", "片", 320, 80), ("加厚包装箱", "个", 45, 50),
        ("折叠笔记本支架", "台", 126, 30), ("桌面增高架", "台", 80, 20),
        ("铝合金理线夹", "套", 215, 50), ("显示器支架", "台", 105, 25)
    ], 1):
        insert(db, "products", dict(sku=f"YC-{i:04d}", name=name, unit=unit, stock=stock, min_stock=minimum))
    for table, names in [("customers", ["云帆办公", "杭州启明科技", "星河商贸"]),
                         ("suppliers", ["华东铝业", "瑞丰五金", "嘉禾包装"])]:
        for name, contact in zip(names, ["王经理", "陈经理", "李经理"]):
            insert(db, table, dict(name=name, contact=contact))
    for name, department, position in [("林晓晨", "仓储部", "仓管员"), ("周明", "生产部", "车间主管"),
                                       ("陈雨", "销售部", "销售经理"), ("李欣", "采购部", "采购员")]:
        insert(db, "employees", dict(name=name, department=department, position=position))
    for table, items in [("sales", [(5, 20, 89), (6, 36, 129), (8, 15, 239), (7, 50, 28)]),
                         ("purchases", [(1, 50, 26), (2, 100, 12), (4, 200, 3)])]:
        for i, (pid, qty, price) in enumerate(items):
            insert(db, table, dict(partner_id=i%3+1, product_id=pid, qty=qty, price=price))
    for pid, qty in [(5, 25), (6, 40), (8, 30)]:
        insert(db, "production", dict(product_id=pid, qty=qty, material_id=1, material_qty=qty*2))
    transition(db, "purchases", 1, "receive")
    transition(db, "production", 1, "start")
    transition(db, "production", 1, "finish")
    transition(db, "production", 2, "start")
    transition(db, "sales", 1, "ship")
    insert(db, "warehouses", dict(name="成品仓"))
    for name in ("原材料", "包装耗材", "成品"):
        insert(db, "categories", dict(name=name))
    db.execute("UPDATE products SET category_id=CASE WHEN id<4 THEN 1 WHEN id=4 THEN 2 ELSE 3 END")
    insert(db, "transfers", dict(from_id=1, to_id=2, product_id=5, qty=30))
    insert(db, "boms", dict(product_id=5, items=[dict(material_id=1, qty=2), dict(material_id=3, qty=4)]))
    insert(db, "production", dict(bom_id=1, qty=10))


from excel_io import register as register_excel
register_excel(app, authorize, state, database, insert)

from records import register as register_records
register_records(app, authorize, database, Partner, Named)
