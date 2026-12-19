"""Edit descriptive fields while preserving stock, SKU, units and business references."""
from fastapi import Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

import access


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: int = Field(gt=0, le=2**53-1)
    before: dict
    after: dict


class Goods(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=120)
    min_stock: int = Field(strict=True, ge=0, le=10**9)
    category_id: int | None = Field(gt=0, le=2**53-1)


def register(app, authorize, database, partner_model, named_model):
    models = {"products": Goods, "customers": partner_model, "suppliers": partner_model,
              "categories": named_model, "warehouses": named_model}
    labels = {"name":"名称", "contact":"联系人", "phone":"电话",
              "category_id":"分类", "min_stock":"安全库存"}

    @app.post("/api/records/{table}")
    def update(table: str, form: Change, token=Depends(authorize)):
        if table not in models:
            raise HTTPException(404, "不支持此档案")
        fields = tuple(models[table].model_fields)
        if set(form.before) != set(fields) or set(form.after) != set(fields):
            raise HTTPException(422, "请提交完整的可编辑字段")
        values = models[table].model_validate(form.after).model_dump()
        with database() as db:
            user = access.current(db, token)
            access.permission(user, table)
            row = db.execute(f"SELECT {','.join(fields)} FROM {table} WHERE id=?", (form.id,)).fetchone()
            if not row:
                raise HTTPException(404, "记录不存在")
            if dict(row) != form.before:
                raise HTTPException(409, "档案已被其他人修改，请关闭窗口刷新后重试")
            changed = [k for k in fields if values[k] != row[k]]
            if not changed:
                raise HTTPException(422, "没有需要保存的修改")
            assignments = ",".join(f"{k}=?" for k in changed)
            db.execute(f"UPDATE {table} SET {assignments} WHERE id=?",
                       [values[k] for k in changed] + [form.id])
            detail = f"{access.LABELS[table]} #{form.id} · " + "、".join(labels[k] for k in changed)
            access.log(db, user, "维护档案", detail)
        return {"id": form.id}
