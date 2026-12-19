const assert = require("node:assert/strict");

// The caller owns an isolated Compose stack populated with synthetic users.
module.exports = async function checkRoles(browser, host, password) {
  for(const [username, allowed, denied] of [
    ["warehouse","扫码出入库","审批中心"],
    ["supervisor","审批中心","薪资管理"],
    ["finance","财务管理","销售订单"],
    ["personnel","薪资管理","经营分析"],
  ]) {
    const page = await browser.newPage({viewport:{width:1440,height:960}});
    page.setDefaultTimeout(6000);
    const errors = [];
    page.on("pageerror", e=>errors.push(e.message));
    try {
      await page.goto("http://" + host);
      await page.locator("input").first().fill(username);
      await page.locator("input").last().fill(password);
      await page.locator("form button").click();
      const sidebar=page.locator("aside");
      await require("./navigate.cjs")(page,allowed);
      await page.locator("h1").filter({hasText:allowed}).waitFor();
      assert.equal(await sidebar.locator("[data-page]").filter({hasText:denied}).count(),0);
      if(username==="warehouse"){
        const input=page.getByPlaceholder(/扫描条码或输入/);
        assert.ok((await input.boundingBox()).width>180);
        await input.fill("6931812345608");
        await input.press("Enter");
        page.once("dialog", d=>d.accept());
        await page.getByRole("button",{name:"确认入库"}).click();
        await page.getByText(/已完成本批次/).waitFor();
      }
      if(username==="supervisor"){
        await page.getByRole("button",{name:"审核",exact:true}).first().click();
        await page.getByRole("button",{name:"批准订单"}).click();
        await page.getByRole("button",{name:"批准订单"}).waitFor({state:"hidden"});
      }
      if(username==="finance"){
        await page.getByRole("button",{name:"应付账款"}).click();
        await page.locator("tbody tr").first().waitFor();
        await sidebar.getByRole("button",{name:"经营分析"}).click();
        await page.getByText("销售净额",{exact:true}).first().waitFor();
      }
      if(username==="personnel"){
        await page.getByRole("button",{name:"工资明细"}).first().click();
        await page.locator("form.workforce").waitFor();
      }
      assert.deepEqual(errors,[]);
      console.log(username, "OK");
    } finally {await page.close()}
  }
};
