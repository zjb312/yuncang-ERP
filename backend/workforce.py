"""Monthly attendance and payroll. Amounts are integer cents."""
from calendar import monthrange
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

Money = Annotated[int, Field(ge=0, le=100_000_000)]
Key = Annotated[int, Field(gt=0, lt=2**53)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Salary(Input):
    employee_id: Key
    base: Money
    rate: Money


class Monthly(Input):
    employee_id: Key
    month: str = Field(pattern=r"^[1-9][0-9]{3}-(0[1-9]|1[0-2])$")


class Attendance(Monthly):
    scheduled: int = Field(ge=1, le=31)
    worked: int = Field(ge=0, le=31)
    leave: int = Field(ge=0, le=31)
    overtime: int = Field(ge=0, le=744)


class Payroll(Monthly):
    bonus: Money = 0
    deduction: Money = 0


class Action(Input):
    id: Key
    action: Literal["confirm", "pay", "withdraw"]


MODELS = {"attendance": Attendance, "salaries": Salary, "payroll": Payroll, "payactions": Action}


def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS salaries (
        id INTEGER PRIMARY KEY, employee_id INTEGER UNIQUE REFERENCES employees,
        base INTEGER, rate INTEGER)""")
    db.execute("""CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT, employee_id INTEGER REFERENCES employees, month TEXT,
        scheduled INTEGER, worked INTEGER, leave INTEGER, overtime INTEGER,
        UNIQUE(employee_id,month))""")
    db.execute("""CREATE TABLE IF NOT EXISTS payroll (
        id INTEGER PRIMARY KEY AUTOINCREMENT, employee_id INTEGER REFERENCES employees, month TEXT,
        name TEXT, department TEXT, scheduled INTEGER, worked INTEGER, leave INTEGER,
        overtime INTEGER, base INTEGER, rate INTEGER, earned INTEGER,
        bonus INTEGER, deduction INTEGER, total INTEGER, status TEXT DEFAULT '待确认',
        created_at TEXT, confirmed_at TEXT, paid_at TEXT, UNIQUE(employee_id,month))""")


def enrich(db, result):
    for table in ("attendance", "salaries", "payroll"):
        result[table] = [dict(r) for r in db.execute(f"SELECT * FROM {table} ORDER BY id DESC")]


def submit(db, table, data):
    form = MODELS[table].model_validate(data)
    now = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")
    if table == "payactions":
        if form.action == "withdraw":
            change = db.execute("DELETE FROM payroll WHERE id=? AND status='待确认'", (form.id,))
        else:
            start, end, stamp = ("待确认", "已确认", "confirmed_at") if form.action == "confirm" else (
                "已确认", "已发放", "paid_at")
            change = db.execute(f"UPDATE payroll SET status=?,{stamp}=? WHERE id=? AND status=?",
                                (end, now, form.id, start))
        if not change.rowcount:
            raise HTTPException(409, "工资单状态已变化，请刷新后重试")
        return form.id

    eid = form.employee_id
    employee = db.execute("SELECT * FROM employees WHERE id=?", (eid,)).fetchone()
    if not employee:
        raise HTTPException(404, "员工不存在")
    if table == "salaries":
        return db.execute("""INSERT INTO salaries(employee_id,base,rate) VALUES(?,?,?)
            ON CONFLICT(employee_id) DO UPDATE SET base=excluded.base,rate=excluded.rate
            RETURNING id""", (eid, form.base, form.rate)).fetchone()[0]

    key = (eid, form.month)
    if db.execute("SELECT 1 FROM payroll WHERE employee_id=? AND month=?", key).fetchone():
        raise HTTPException(409, "该月已有工资单，考勤已锁定。待确认的工资单可撤回后重算")
    if table == "attendance":
        days = monthrange(*map(int, form.month.split("-")))[1]
        if form.scheduled > days or form.worked + form.leave > form.scheduled or form.overtime > days*24:
            raise HTTPException(422, "请核对应出勤天数、出勤与请假合计及加班时数")
        return db.execute("""INSERT INTO attendance(employee_id,month,scheduled,worked,leave,overtime)
            VALUES(?,?,?,?,?,?) ON CONFLICT(employee_id,month) DO UPDATE SET
            scheduled=excluded.scheduled,worked=excluded.worked,leave=excluded.leave,
            overtime=excluded.overtime RETURNING id""",
            (*key, form.scheduled, form.worked, form.leave, form.overtime)).fetchone()[0]

    row = db.execute("""SELECT a.scheduled,a.worked,a.leave,a.overtime,s.base,s.rate
        FROM attendance a JOIN salaries s USING(employee_id)
        WHERE employee_id=? AND month=?""", key).fetchone()
    if not row:
        raise HTTPException(422, "请先登记考勤和设置薪资")
    days, worked, leave, hours, base, rate = row
    earned = (base * worked + days // 2) // days
    total = earned + hours * rate + form.bonus - form.deduction
    if total < 0:
        raise HTTPException(422, "扣减金额超过应发金额")
    return db.execute("""INSERT INTO payroll(employee_id,month,name,department,scheduled,worked,
        leave,overtime,base,rate,earned,bonus,deduction,total,created_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (*key, employee["name"], employee["department"],
        days, worked, leave, hours, base, rate, earned, form.bonus, form.deduction, total, now)).lastrowid
