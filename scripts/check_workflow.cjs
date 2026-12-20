const assert = require("node:assert/strict");

// Run only against the throwaway demo created by screenshots.cjs.
module.exports = async function checkWorkflow(page) {
  const token = await page.evaluate(() => sessionStorage.token);
  async function api(path, data, expected = 200) {
    const res = await page.request.fetch(new URL("/api/" + path, page.url()).href, {
      method: data ? "POST" : "GET",
      headers: { Authorization: "Bearer " + token },
      data,
    });
    const body = await res.json();
    assert.equal(res.status(), expected, path + " " + JSON.stringify(body.detail));
    return body;
  }
  const create = async (path, data) => (await api(path, data)).id;
  const category = await create("categories", { name: "联调分类" });
  const warehouse = await create("warehouses", { name: "联调仓" });
  const product = (sku) => create("products", {
    name: sku, sku, unit: "件", stock: 0, min_stock: 1, category_id: category,
  });
  const a = await product("CHECK-A");
  const b = await product("CHECK-B");
  const finished = await product("CHECK-FG");
  const trade = (pid, qty) => ({ product_id: pid, qty, price: 1 });
  const po = await create("purchases", {
    warehouse_id: 1, partner_id: 1, items: [trade(a, 20), trade(b, 10)],
  });
  await api("purchases/" + po + "/receive", {}, 409);
  await api("purchases/" + po + "/approve", {note:"已复核"});
  await api("purchases/" + po + "/receive", {});
  const transfer = (pid, qty) => create("transfers", {
    product_id: pid, qty, from_id: 1, to_id: warehouse,
  });
  await transfer(a, 6);
  const bom = await create("boms", {
    product_id: finished,
    items: [{ material_id: a, qty: 2 }, { material_id: b, qty: 1 }],
  });
  const job = await create("production", { bom_id: bom, qty: 3, warehouse_id: warehouse });
  const snapshot = await api("state");
  await api("production/" + job + "/start", {}, 409);
  assert.deepEqual(await api("state"), snapshot, "Failed issue must roll back all rows");
  await transfer(b, 3);
  await api("production/" + job + "/start", {});
  await api("production/" + job + "/finish", {});
  const so = await create("sales", {
    warehouse_id: warehouse, partner_id: 1, items: [trade(finished, 2)],
  });
  await api("sales/" + so + "/approve", {});
  await api("sales/" + so + "/reserve", {});
  const held=await api("state");
  const available=held.stocks.find(s=>s.product_id===finished && s.warehouse_id===warehouse);
  assert.equal(available.qty,3);
  assert.equal(available.available,1);
  await api("transfers",{product_id:finished,qty:2,from_id:warehouse,to_id:1},409);
  await api("sales/" + so + "/pick", {});
  await api("sales/" + so + "/ship", {});
  const state = await api("state");
  for (const [pid, expected, local] of [[a, 14, 0], [b, 7, 0], [finished, 1, 1]]) {
    const balances = state.stocks.filter(x => x.product_id === pid);
    assert.equal(balances.reduce((sum, x) => sum + x.qty, 0), expected);
    assert.equal(balances.find(x => x.warehouse_id === warehouse)?.qty ?? 0, local);
    assert.equal(state.products.find(x => x.id === pid).stock, expected);
  }
  console.log("Purchase, transfer, shortage rollback, BOM production and sale passed");
};
