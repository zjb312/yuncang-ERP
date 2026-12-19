// Navigate via the same accordion controls used by keyboard and touch users.
module.exports = async function navigate(page, label) {
  const target=page.locator("nav [data-page]").filter({hasText:label}).first();
  await target.waitFor({state:"attached"});
  const parent=target.locator("xpath=ancestor::section[1]").locator("button.parent");
  if(await parent.count() && await parent.getAttribute("aria-expanded")!=="true")await parent.click();
  await target.click();
};
