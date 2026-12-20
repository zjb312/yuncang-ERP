"""Warehouse stock holds and picking, under the caller's BEGIN IMMEDIATE lock."""
import json

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field


class Line(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    product_id: int = Field(gt=0, le=10**9)
    qty: int = Field(gt=0, le=10**9)


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int | None = Field(default=None, ge=0)
    items: list[Line] | None = Field(default=None, min_length=1, max_length=100)


def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS reservations(
        order_id INTEGER NOT NULL REFERENCES sales, product_id INTEGER NOT NULL REFERENCES products,
        warehouse_id INTEGER NOT NULL REFERENCES warehouses, qty INTEGER NOT NULL CHECK(qty>0),
        picked INTEGER NOT NULL CHECK(picked BETWEEN 0 AND qty), PRIMARY KEY(order_id,product_id))""")
    db.execute("CREATE INDEX IF NOT EXISTS held_stock ON reservations(warehouse_id,product_id)")
    db.execute("""CREATE TABLE IF NOT EXISTS reservation_events(
        id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES sales,
        action TEXT NOT NULL, username TEXT NOT NULL, created_at TEXT NOT NULL, items TEXT NOT NULL)""")
    db.execute("CREATE INDEX IF NOT EXISTS held_events ON reservation_events(order_id,id)")


def enrich(db, result):
    sales = {o["id"]: o for o in result["sales"]}
    for order in sales.values():
        order.update(reservation_version=0, reservation_history=[])
        for item in order["items"]:
            item.update(reserved_qty=0, picked_qty=0)
    stocks = {(s["warehouse_id"],s["product_id"]):s for s in result["stocks"]}
    for s in stocks.values():
        s.update(available=s["qty"], reserved=0)
    lines = {(o["id"],i["product_id"]):i for o in sales.values() for i in o["items"]}
    for oid,pid,wh,qty,picked in db.execute("SELECT order_id,product_id,warehouse_id,qty,picked FROM reservations"):
        lines[oid,pid].update(reserved_qty=qty,picked_qty=picked)
        stocks[wh,pid]["available"] -= qty
        stocks[wh,pid]["reserved"] += qty
    for event in db.execute("SELECT * FROM reservation_events ORDER BY id"):
        row = dict(event)
        order = sales[row.pop("order_id")]
        row["items"] = json.loads(row["items"])
        order["reservation_version"] = row["id"]
        order["reservation_history"].append(row)


def available(db, wh, pid):
    return db.execute("""SELECT COALESCE((SELECT qty FROM stocks WHERE warehouse_id=? AND product_id=?),0)
        - COALESCE((SELECT SUM(qty) FROM reservations WHERE warehouse_id=? AND product_id=?),0)""",
                      (wh,pid,wh,pid)).fetchone()[0]


def adjust(db, order, action, data, username, ts):
    oid, wh = order["id"],order["warehouse_id"]
    held = {pid:(qty,picked) for pid,qty,picked in db.execute(
        "SELECT product_id,qty,picked FROM reservations WHERE order_id=?", (oid,))}
    if action in ("ship","cancel"):
        if not held:
            return
        requested = {i["product_id"]:i["qty"] for i in data} if action=="ship" else {p:v[0] for p,v in held.items()}
    else:
        if order["approval"]!="已批准" or order["status"] not in ("待发货","部分发货"):
            raise HTTPException(409,"仅已批准且待发货的订单可预留、释放或拣货")
        form = Request.model_validate(data)
        version = db.execute("SELECT COALESCE(MAX(id),0) FROM reservation_events WHERE order_id=?", (oid,)).fetchone()[0]
        if form.version is not None and form.version != version:
            raise HTTPException(409,"预留或拣货记录已更新，请刷新重试")
        requested = {i.product_id:i.qty for i in form.items} if form.items else None
        if requested is not None and (len(requested)!=len(form.items) or requested.keys()-{i["product_id"] for i in order["items"]}):
            raise HTTPException(422,"预留明细必须来自本单且商品不能重复")

    changes = []
    for line in order["items"]:
        pid = line["product_id"]
        qty, picked = held.get(pid,(0,0))
        if action=="reserve":
            limit = min(line["qty"]-line["fulfilled_qty"]-qty,available(db,wh,pid))
        elif action=="pick":
            limit = qty-picked
        else:
            limit = qty
        n = requested.get(pid,0) if requested is not None else limit
        if action=="ship":
            n = min(n,qty)
        if n>limit:
            raise HTTPException(409,"数量超过剩余需求、可用库存或可操作预留量")
        if not n:
            continue
        if action=="reserve":
            qty += n
        elif action=="pick":
            picked += n
        else:
            qty -= n
            picked = max(0,picked-n) if action=="ship" else min(picked,qty)
        if qty:
            db.execute("""INSERT INTO reservations VALUES(?,?,?,?,?)
                ON CONFLICT(order_id,product_id) DO UPDATE SET qty=excluded.qty,picked=excluded.picked""",
                       (oid,pid,wh,qty,picked))
        else:
            db.execute("DELETE FROM reservations WHERE order_id=? AND product_id=?",(oid,pid))
        changes.append(dict(product_id=pid,qty=n))
    if changes:
        db.execute("""INSERT INTO reservation_events(order_id,action,username,created_at,items)
            VALUES(?,?,?,?,?)""",(oid,action,username,ts,json.dumps(changes)))
    elif action not in ("ship","cancel"):
        raise HTTPException(409,"没有可操作数量，请核对库存与当前进度")
