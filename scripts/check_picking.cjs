const assert=require("node:assert/strict");
const navigate=require("./navigate.cjs");

// Only for the isolated Compose fixture created by screenshots.cjs.
module.exports=async function checkPicking(page) {
  await navigate(page,"商品库存");
  await page.locator("tbody tr").filter({hasText:"YC-0005"}).getByText("库存明细").click();
  const stock=page.locator(".stock-panel");
  await stock.getByText(/预留来源/).waitFor();
  await stock.locator("tbody button").first().click();
  const detail=page.locator(".allocation .detail");
  await detail.getByText("打印拣货单").click();
  const print=page.locator("dialog[open]");
  assert.equal(await print.locator("tbody tr").count(),2);
  await print.getByText("关闭").click();
  for (const [action,confirm] of [["分配库存","确认预留"],["确认拣货","登记拣货"],["释放预留","确认释放"]]) {
    await detail.getByRole("button",{name:action,exact:true}).click();
    const form=page.locator("form.reserve-form");
    await form.locator("input").first().fill("1");
    await form.locator("input").last().fill("0");
    await form.getByRole("button",{name:confirm}).click();
    await form.waitFor({state:"hidden"});
  }
  await detail.getByRole("button",{name:"发货",exact:true}).click();
  const form=page.locator("form.fulfillment");
  await form.locator(".batch-row input").first().fill("1");
  await form.getByRole("button",{name:"确认本批发货"}).click();
  await form.waitFor({state:"hidden"});
  const row=detail.locator("tbody tr").filter({hasText:"YC-0005"});
  assert.equal(await row.locator("td").nth(3).innerText(),"31");
  assert.equal(await row.locator("td").nth(4).innerText(),"20");
  console.log("Stock detail, reservation, picking, release and partial shipment OK");
};
