const { chromium } = require("playwright");
const { execFileSync } = require("node:child_process");
const path = require("node:path");
const fs = require("node:fs");

const dest = path.resolve(__dirname, "../docs/screenshots");
const project = "yuncang-demo-" + process.pid;
function compose(...args) {
  return execFileSync("docker", [
    "compose", "-p", project, "-f", path.join(__dirname, "screenshots.yaml"), ...args,
  ], { encoding: "utf8" }).trim();
}

async function capture() {
  let browser;
  const staging = fs.mkdtempSync(path.join(require("node:os").tmpdir(), "erp-shots-"));
  try {
    compose("up", "-d", "--wait");
    const host = compose("port", "web", "80");
    if (!/^127\.0\.0\.1:\d+$/.test(host)) throw Error("Unexpected demo address");
    browser = await chromium.launch({
      channel: process.platform === "win32" ? "msedge" : undefined,
    });
    const page = await browser.newPage({ reducedMotion:"reduce", viewport: { width: 1440, height: 960 } });
    page.setDefaultTimeout(8000);
    await page.goto("http://" + host);
    await page.locator("input").first().waitFor();
    await page.screenshot({path:path.join(staging,"login.png"),animations:"disabled"});
    await page.locator("input").nth(0).fill("admin");
    await page.locator("input").nth(1).fill("admin");
    await page.locator("form button").last().click();
    await page.getByText("运营概览", { exact: true }).waitFor();
    const headers = {Authorization: "Bearer " + await page.evaluate(() => sessionStorage.token)};
    const state = await (await page.request.get("http://" + host + "/api/state", {headers})).json();
    const month = new Date(Date.now()+28800000).toISOString().slice(0,7);
    const password = require("node:crypto").randomUUID();
    const stock = state.stocks.find(x => x.warehouse_id === 1 && x.product_id === 4).qty;
    for (const [endpoint, data] of [
      ["users", {username:"warehouse", role:"operator",password}],
      ["users", {username:"supervisor", role:"manager",password}],
      ["users", {username:"personnel", role:"hr",password}],
      ["users", {username:"finance", role:"finance",password}],
      ["salaries", {employee_id:1,base:800000,rate:5000}],
      ["attendance", {employee_id:1,month,scheduled:22,worked:21,leave:1,overtime:6}],
      ["payroll", {employee_id:1,month,bonus:20000,deduction:10000}],
      ["salaries", {employee_id:2,base:960000,rate:6500}],
      ["attendance", {employee_id:2,month,scheduled:22,worked:22,leave:0,overtime:2}],
      ["payroll", {employee_id:2,month,bonus:30000,deduction:10000}],
      ["payactions", {id:2,action:"confirm"}],
      ["barcodes",{product_id:5,code:"6931812345608"}],
      ["scans",{warehouse_id:1,direction:"in",reference:"demo-scan",reason:"样品归还",items:[{code:"YC-0006",product_id:6,qty:2}]}],
      ["counts", {warehouse_id: 1, product_id: 4, expected: stock, actual: stock-1, reason: "包装箱破损"}],
      ["returns", {kind:"sales", order_id:1, product_id:5, qty:2, reason:"客户退回未拆封商品"}],
      ["returns", {kind:"purchases", order_id:1, product_id:1, qty:3, reason:"板材规格不符"}],
      ["payments", {kind:"sales", order_id:1, cents:80000, reason:"首笔货款"}],
    ]) {
      const res = await page.request.post("http://" + host + "/api/" + endpoint, {headers,data});
      if (!res.ok()) throw Error(await res.text());
    }
    const post = async (path,data) => {
      const r=await page.request.post("http://"+host+"/api/"+path,{headers,data});
      if (!r.ok()) throw Error(await r.text());
      return r.json();
    };
    const order = await post("sales",{partner_id:1,warehouse_id:1,items:[
      {product_id:5,qty:120,price:89},{product_id:8,qty:110,price:239}]});
    await post("sales/"+order.id+"/approve",{note:"按交付计划分批发货"});
    await post("sales/"+order.id+"/ship",{items:[{product_id:5,qty:12},{product_id:8,qty:8}],
      reference:"demo-shipment",note:"首批发往杭州仓"});
    await post("sales/"+order.id+"/reserve",{items:[{product_id:5,qty:32},{product_id:8,qty:27}]});
    await post("sales/"+order.id+"/pick",{items:[{product_id:5,qty:20},{product_id:8,qty:12}]});
    await post("purchases/2/receive",{items:[{product_id:2,qty:10}],note:"首批验收",reference:"demo-receipt"});
    // Distribute the disposable demo's opening balances over the preceding week.
    compose("exec","-T","api","python","-c",`import sqlite3, os
db=sqlite3.connect(os.environ['DB_PATH'])
for i,days in enumerate([6,6,5,4,4,4,3,2,2,1,1,1,1,0,0,0,0,0,0,0],1):
    db.execute("UPDATE movements SET created_at=datetime(created_at,?) WHERE id=?",("-"+str(days)+" days",i))
db.commit()`);
    await page.reload();
    await page.getByText("运营概览", { exact: true }).waitFor();
    await page.setViewportSize({width:1440,height:1040});
    fs.mkdirSync(dest, { recursive: true });
    for (const [label, name] of [
      ["工作台", "dashboard"], ["销售订单", "sales"],
      ["预留与拣货","reservations"], ["补货计划","planning"], ["档案维护","records"], ["采购订单","purchases"],
      ["生产工单", "production"], ["商品库存", "inventory"],
      ["库存流水", "movements"], [/调拨/, "transfers"],
      [/物料清单|BOM/i, "bom"], [/仓库管理|仓库档案/, "warehouses"],
      ["库存盘点","counts"], ["销售退货","returns"], ["采购退货","purchase-returns"],
      ["经营分析","reports"], ["审批中心","approvals"], ["扫码出入库","scan"],
      ["考勤管理","attendance"], ["薪资管理","payroll"], ["账号权限","users"], ["操作审计","audit"],
      ["财务管理","finance"], ["Excel 导入导出","excel"],
    ]) {
      await require("./navigate.cjs")(page,label);
      if (name === "excel") {
        const [download] = await Promise.all([
          page.waitForEvent("download"),
          page.getByRole("button", {name: "下载模板"}).click(),
        ]);
        if (await download.failure()) throw Error("Excel download failed");
      } else await page.locator("tbody tr").first().waitFor();
      if (name === "sales") {
        await page.getByRole("button", { name: /新增销售/ }).click();
        const form = page.locator("form.trade");
        await form.locator("select").first().selectOption("1");
        await form.getByRole("button", { name: "添加商品" }).click();
        for (const [i, id, qty, price] of [[0, "5", "12", "89"], [1, "6", "8", "129"]]) {
          const row = form.locator(".order-line").nth(i);
          await row.locator("select").selectOption(id);
          await row.locator("input").first().fill(qty);
          await row.locator("input").last().fill(price);
        }
        await form.locator(".order-total").filter({ hasText: /2,?100\.00/ }).waitFor();
        await page.screenshot({ path: path.join(staging, "order.png"), animations: "disabled" });
        await form.getByRole("button", { name: "保存" }).click();
        await form.waitFor({ state: "hidden" });
        await page.locator("tbody tr").first().filter({ hasText: /2,?100\.00/ }).waitFor();
      }
      if (name === "scan") {
        for (const code of ["YC-0006","6931812345608","6931812345608"]) {
          const input = page.getByPlaceholder(/扫描条码或输入/);
          await input.fill(code);
          await input.press("Enter");
        }
        await page.locator("tbody input").nth(1).waitFor();
      }
      await page.mouse.move(2,2);
      await page.evaluate(() => document.fonts.ready);
      await page.screenshot({ path: path.join(staging, name + ".png"), animations: "disabled", fullPage: true });
      if (name === "sales") {
        await page.getByRole("button", {name:"打印",exact:true}).first().click();
        const dialog = page.locator("dialog.preview-sheet");
        await dialog.waitFor();
        await page.screenshot({path:path.join(staging,"print.png"),animations:"disabled"});
        await dialog.getByRole("button",{name:"关闭"}).click();
      }
      if (name === "sales") {
        await page.locator("tbody tr").filter({hasText:"部分发货"}).first().getByText("分批发货").click();
        const modal=page.locator("form.fulfillment");
        await modal.locator(".history").first().waitFor();
        await page.screenshot({path:path.join(staging,"fulfillment.png"),animations:"disabled"});
        await modal.getByRole("button",{name:"打印批次"}).first().click();
        const preview=page.locator("dialog.preview-sheet");
        await preview.getByText("销售出库单",{exact:true}).waitFor();
        await preview.getByRole("button",{name:"关闭"}).click();
        await modal.getByRole("button",{name:"关闭"}).click();
      }
      if (name === "production") {
        await page.getByRole("button", { name: "新增生产工单" }).click();
        const form = page.locator("form.production");
        await form.locator('input[type="number"]').first().fill("90");
        await form.getByText(/360/).first().waitFor();
        await page.screenshot({ path: path.join(staging, "demand.png"), animations: "disabled" });
        await form.getByRole("button", { name: "关闭" }).click();
      }
      if(name==="dashboard")await page.setViewportSize({width:1440,height:960});
      console.log(label, name);
    }
    await require("./check_roles.cjs")(browser, host, password);
    await require("./check_picking.cjs")(page);
    await require("./check_supply.cjs")(page);
    await require("./check_workflow.cjs")(page);
    for (const file of fs.readdirSync(staging)) {
      fs.copyFileSync(path.join(staging, file), path.join(dest, file));
    }
  } finally {
    fs.rmSync(staging, { recursive: true, force: true });
    await browser?.close();
    compose("down");
  }
}
capture().catch(err => { console.error(err); process.exitCode = 1; });
