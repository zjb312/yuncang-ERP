"""Keyboard scanner batches, executed inside the caller's inventory transaction."""
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, PositiveInt


class Binding(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    product_id: PositiveInt
    code: str = Field(pattern=r"^[!-~]{1,64}$")


class Line(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: PositiveInt
    code: str = Field(min_length=1, max_length=120)
    qty: int = Field(strict=True, gt=0, le=10**9)


class Batch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    warehouse_id: PositiveInt
    direction: Literal["in", "out"]
    reference: str = Field(pattern=r"^[a-zA-Z0-9-]{8,64}$")
    reason: str = Field(default="", max_length=80)
    items: list[Line] = Field(min_length=1, max_length=100)


def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS barcodes(
        product_id INTEGER PRIMARY KEY REFERENCES products,
        code TEXT UNIQUE NOT NULL COLLATE NOCASE)""")
    db.execute("""CREATE TABLE IF NOT EXISTS scans(
        id INTEGER PRIMARY KEY, reference TEXT UNIQUE NOT NULL,
        warehouse_id INTEGER NOT NULL REFERENCES warehouses,
        direction TEXT NOT NULL, reason TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now','+8 hours')))""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS protect_codes BEFORE INSERT ON products
        WHEN EXISTS(SELECT 1 FROM barcodes WHERE code=NEW.sku)
        BEGIN SELECT RAISE(ABORT, 'duplicate barcode'); END""")


def enrich(db, result):
    codes = dict(db.execute("SELECT product_id,code FROM barcodes"))
    for product in result.get("products", []):
        product["barcode"] = codes.get(product["id"])


def submit(db, table, data, move):
    if table == "barcodes":
        item = Binding.model_validate(data)
        if db.execute("SELECT 1 FROM products WHERE sku=? AND id<>?", (item.code,item.product_id)).fetchone():
            raise HTTPException(409,"该编码已用于其他商品")
        db.execute("""INSERT INTO barcodes(product_id,code) VALUES(?,?)
            ON CONFLICT(product_id) DO UPDATE SET code=excluded.code""", (item.product_id,item.code))
        return item.product_id

    batch = Batch.model_validate(data)
    if db.execute("SELECT 1 FROM scans WHERE reference=?", (batch.reference,)).fetchone():
        raise HTTPException(409,"本批次已入账，请刷新后核对库存流水")
    if len({i.product_id for i in batch.items}) != len(batch.items):
        raise HTTPException(422,"同一商品请合并数量")
    key = db.execute("INSERT INTO scans(reference,warehouse_id,direction,reason) VALUES(?,?,?,?)",
                     (batch.reference,batch.warehouse_id,batch.direction,batch.reason)).lastrowid
    direction = 1 if batch.direction == "in" else -1
    label = "扫码入库" if direction == 1 else "扫码出库"
    for item in batch.items:
        if not db.execute("""SELECT 1 FROM products p LEFT JOIN barcodes b ON p.id=b.product_id
                WHERE p.id=? AND (p.sku=? OR b.code=?)""",(item.product_id,item.code,item.code)).fetchone():
            raise HTTPException(409,"条码与商品不符，请重新扫描")
        move(db,item.product_id,item.qty*direction,
             f"{label} SC{key:06d} {batch.reason}".strip(),batch.warehouse_id)
    return key
