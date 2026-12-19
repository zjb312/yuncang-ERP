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
      ["库存流水", "movements"],
    ]) {
      await page.locator("aside").getByRole("button", { name: label }).click();
      await page.locator("tbody tr").first().waitFor();
      await page.evaluate(() => document.fonts.ready);
      await page.screenshot({ path: path.join(dest, name + ".png"), animations: "disabled", fullPage: true });
      console.log(label, name);
    }
  } finally {
    await browser?.close();
    compose("down");
  }
}
capture().catch(err => { console.error(err); process.exitCode = 1; });
