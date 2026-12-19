const assert = require("node:assert/strict");

// Use the same isolated, seeded warehouse as the screenshot session.
module.exports = async function checkSupply(page) {
  const go = label => require("./navigate.cjs")(page,label);
  await go("补货计划");
  await page.getByLabel("全选建议采购").check();
  await page.getByRole("button",{name:/生成采购单/}).click();
  const draft = page.locator("form.replenish");
  await draft.locator("select").selectOption("1");
  for (const field of await draft.getByLabel("采购单价").all()) await field.fill("15.25");
  await draft.getByText("确认生成采购单").click();
  await page.getByText(/采购单已提交/).waitFor();
  await go("采购订单");
  await page.getByLabel("订单进度").selectOption("待审批");
  assert.ok(await page.locator("tbody tr").count());
  await page.getByLabel("订单进度").selectOption("部分入库");
  await page.getByRole("button",{name:"分批入库",exact:true}).first().click();
  const modal=page.locator("form.fulfillment");
  await modal.locator(".batch-row input").first().fill("3");
  await modal.getByText("确认本批入库").click();
  await modal.waitFor({state:"hidden"});
  await page.getByText("13 / 100",{exact:true}).waitFor();
  await go("档案维护");
  await page.getByRole("button",{name:"编辑"}).first().click();
  await page.locator(".overlay input[type=number]").fill("42");
  await page.getByText("保存修改").click();
  await page.getByText(/^已更新 /).waitFor();
  await page.keyboard.press("Control+k");
  await page.locator(".finder input").fill("YC-0005");
  await page.keyboard.press("Enter");
  await page.locator("tbody").getByText("YC-0005",{exact:true}).waitFor();
  console.log("Replenishment, partial receipt, edit and quick search OK");
};
