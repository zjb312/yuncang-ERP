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
    const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
    page.setDefaultTimeout(8000);
    await page.goto("http://" + host);
    await page.locator("input").nth(0).fill("admin");
    await page.locator("input").nth(1).fill("admin");
    await page.locator("form button").last().click();
    await page.getByText("运营概览", { exact: true }).waitFor();
    fs.mkdirSync(dest, { recursive: true });
    for (const [label, name] of [
      ["工作台", "dashboard"], ["销售订单", "sales"],
      ["生产工单", "production"], ["商品库存", "inventory"],
      ["库存流水", "movements"], [/调拨/, "transfers"],
      [/物料清单|BOM/i, "bom"], [/仓库管理|仓库档案/, "warehouses"],
    ]) {
      await page.locator("aside").getByRole("button", { name: label }).click();
      await page.locator("tbody tr").first().waitFor();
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
      await page.evaluate(() => document.fonts.ready);
      await page.screenshot({ path: path.join(staging, name + ".png"), animations: "disabled", fullPage: true });
      if (name === "production") {
        await page.getByRole("button", { name: "新增生产工单" }).click();
        const form = page.locator("form.production");
        await form.locator('input[type="number"]').first().fill("90");
        await form.getByText(/360/).first().waitFor();
        await page.screenshot({ path: path.join(staging, "demand.png"), animations: "disabled" });
        await form.getByRole("button", { name: "关闭" }).click();
      }
      console.log(label, name);
    }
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
