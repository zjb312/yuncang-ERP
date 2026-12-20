import access
"""Excel interchange for local ERP users."""
from io import BytesIO
import sqlite3
from zipfile import ZipFile

from fastapi import Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from pydantic import ValidationError

HEAD = ("商品编码", "商品名称", "单位", "商品分类", "期初仓库", "期初库存", "安全库存")
MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def sheet(book, name, header, rows):
    ws = book.create_sheet(name)
    ws.append(header)
    for index, row in enumerate(rows, 2):
        ws.append(row)
        for cell in (ws.cell(index, c) for c in range(1, len(row)+1)):
            if isinstance(cell.value, str):
                cell.data_type = "s"
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="245FD5")
        ws.column_dimensions[cell.column_letter].width = 25


def export(data, kind):
    book = Workbook()
    book.remove(book.active)
    def names(table):
        return {r["id"]: r["name"] for r in data[table]}
    product, wh, category = map(names, ("products", "warehouses", "categories"))
    if kind == "template":
        sheet(book, "商品导入", HEAD, [])
        sheet(book, "可选仓库", ["仓库名称"], [(n,) for n in wh.values()])
        sheet(book, "可选分类", ["分类名称"], [(n,) for n in category.values()])
    elif kind == "inventory":
        reserved = {}
        for item in data["stocks"]:
            pid = item["product_id"]
            reserved[pid] = reserved.get(pid,0) + item["reserved"]
        sheet(book, "商品总库存", ("编码","商品","单位","分类","总库存","安全库存","已预留","可用"),
              [(r["sku"],r["name"],r["unit"],category.get(r["category_id"]),r["stock"],r["min_stock"],
                reserved.get(r["id"],0),r["stock"]-reserved.get(r["id"],0)) for r in data["products"]])
        sku = {r["id"]:r["sku"] for r in data["products"]}
        sheet(book, "分仓库存", ("仓库","编码","商品","结存","已预留","可用"),
              [(wh[r["warehouse_id"]],sku[r["product_id"]],product[r["product_id"]],r["qty"],r["reserved"],r["available"]) for r in data["stocks"]])
        sheet(book, "预留明细", ("销售单","仓库","商品编码","商品名称","预留","其中已拣","待拣"),
              [(o["no"],wh[o["warehouse_id"]],sku[i["product_id"]],product[i["product_id"]],
                i["reserved_qty"],i["picked_qty"],i["reserved_qty"]-i["picked_qty"])
               for o in data["sales"] for i in o["items"] if i["reserved_qty"]])
        sheet(book, "库存流水", ("时间","仓库","商品","变动","结存","原因"),
              [(r["created_at"],wh[r["warehouse_id"]],product[r["product_id"]],r["qty"],r["balance"],r["reason"]) for r in data["movements"]])
    elif kind == "orders":
        for key, title, partner in [("sales","销售订单","customers"), ("purchases","采购订单","suppliers")]:
            partners = names(partner)
            sheet(book,title,("单号","日期","往来方","仓库","状态","商品","订购数量","单价","已收发","待收发","已退数量","净履约金额"),
                  [(r["no"],r["created_at"],partners[r["partner_id"]],wh[r["warehouse_id"]],r["status"],
                    product[i["product_id"]],i["qty"],i["price"],i["fulfilled_qty"],
                    0 if r["status"]=="已取消" or r["approval"]=="已驳回" else i["qty"]-i["fulfilled_qty"],
                    i["returned_qty"],round(i["price"]*100)*(i["fulfilled_qty"]-i["returned_qty"])/100)
                   for r in data[key] for i in r["items"]])
            sheet(book,title[:2]+"收发批次",("批次号","订单号","时间","仓库","经办人","商品","本次数量","备注"),
                  [(b["no"],r["no"],b["created_at"],wh[r["warehouse_id"]],b["username"],
                    product[i["product_id"]],i["qty"],b["note"])
                   for r in data[key] for b in r["fulfillments"] for i in b["items"]])
    elif kind == "finance":
        for key, title, partner in [("sales","应收","customers"), ("purchases","应付","suppliers")]:
            partners = names(partner)
            sheet(book,title,("单号","往来方","已履约金额","退货金额","净收付","待结算（负数待退款）"),
                  [(r["no"],partners[r["partner_id"]],*[r[k]/100 for k in ("total_cents","returned_cents","paid_cents","due_cents")])
                   for r in data[key] if r.get("due_cents") is not None])
    else:
        raise HTTPException(404, "未知报表")
    buf = BytesIO()
    book.save(buf)
    return Response(buf.getvalue(),media_type=MIME,headers={"Content-Disposition":f"attachment; filename={kind}.xlsx"})


def parse(content):
    try:
        with ZipFile(BytesIO(content)) as archive:
            if len(archive.infolist()) > 200 or sum(x.file_size for x in archive.infolist()) > 12_000_000:
                raise HTTPException(422,"工作簿过大")
        book = load_workbook(BytesIO(content),read_only=True,keep_links=False)
        try:
            ws = book.worksheets[0]
            if (ws.max_column or 0) > 7 or (ws.max_row or 0) > 1001:
                raise HTTPException(422,"请使用七列模板，每批最多 1000 条")
            rows = ws.iter_rows(max_row=1001,max_col=7,values_only=True)
            if next(rows,None) != HEAD:
                raise HTTPException(422,"首行与模板不符，请下载商品模板")
            result = [(n,r) for n,r in enumerate(rows,2) if any(x is not None for x in r)]
            if not result:
                raise HTTPException(422,"没有可导入的商品")
            return result
        finally:
            book.close()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422,"无法读取文件，请使用未加密的 .xlsx 模板") from exc


def register(app, authorize, state, database, insert):
    @app.get("/api/excel/{kind}")
    def download(kind: str, token=Depends(authorize)):
        result = state(token)
        access.require(result["me"],"manager")
        return export(result,kind)

    def process(content, preview, token):
        rows = parse(content)
        with database() as db:
            user = access.current(db,token)
            access.require(user,"manager")
            lookup = lambda t: {r["name"]:r["id"] for r in db.execute(f"SELECT id,name FROM {t}")}
            categories, warehouses = lookup("categories"), lookup("warehouses")
            for n, row in rows:
                sku,name,unit,category,wh,qty,minimum = (v.strip() if isinstance(v,str) else v for v in row)
                if any(isinstance(x,str) and x.startswith("=") for x in row):
                    raise HTTPException(422,f"第 {n} 行请填写值，不要使用公式")
                if wh not in warehouses or (category and category not in categories):
                    raise HTTPException(422,f"第 {n} 行仓库或分类不存在，请核对名称")
                if any(type(x) is not int or x < 0 for x in (qty,minimum)) or sku is None:
                    raise HTTPException(422,f"第 {n} 行需填写编码和非负整数库存")
                try:
                    insert(db,"products",dict(sku=str(sku),name=name,unit=unit,category_id=categories.get(category),
                                              warehouse_id=warehouses[wh],stock=qty,min_stock=minimum))
                except sqlite3.IntegrityError as exc:
                    raise HTTPException(409,f"第 {n} 行商品编码重复") from exc
                except ValidationError as exc:
                    raise HTTPException(422,f"第 {n} 行商品信息无效") from exc
            if preview:
                db.rollback()
            else:
                access.log(db,user,"导入商品",str(len(rows)))
        return {"count":len(rows),"sample":[row for _,row in rows[:5]]}

    @app.post("/api/excel/import")
    async def upload(request: Request, preview: bool=True, token=Depends(authorize)):
        with database(False) as db:
            access.require(access.current(db,token),"manager")
        buf = bytearray()
        async for chunk in request.stream():
            buf.extend(chunk)
            if len(buf) > 2_097_152:
                raise HTTPException(413,"文件请控制在 2 MB 以内")
        return await run_in_threadpool(process,bytes(buf),preview,token)
