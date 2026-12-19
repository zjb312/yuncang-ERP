import { h, render } from "vue";
import "./print.css";

const money = cents => (cents / 100).toLocaleString("zh-CN", {
  minimumFractionDigits: 2, maximumFractionDigits: 2,
});

function sheet(tab, row, db) {
  const find = (table, id) => db[table]?.find(item => item.id === id) || {};
  const product = id => find("products", id);
  const warehouse = id => find("warehouses", id).name;
  const sale = (row.kind || tab) === "sales";
  const refund = row.cents < 0;
  const direction = sale ? "销售" : "采购";
  const titles = {
    fulfillment: sale ? "销售出库单" : "采购入库单",
    sales: "销售订单", purchases: "采购订单", production: "生产工单",
    transfers: "仓库调拨单", counts: "库存盘点单", returns: direction + "退货单",
    payments: direction + (refund ? "退款单" : sale ? "收款单" : "付款单"),
  };
  const meta = [];
  const add = (label, value) => {
    if (value != null) meta.push(h("div", [h("small", label), String(value)]));
  };
  add("制单时间", row.created_at);
  add("单据状态", row.status);
  const order = row.order_id ? find(row.kind, row.order_id) : row;
  if (row.order_id) add("关联订单", order.no);
  if (order.partner_id) add(sale ? "客户" : "供应商", find(sale ? "customers" : "suppliers", order.partner_id).name);
  add("仓库", warehouse(row.warehouse_id));
  add("调出仓", warehouse(row.from_id));
  add("调入仓", warehouse(row.to_id));
  let labels = ["商品编码", "商品名称", "单位", "数量"];
  const item = id => {
    const p = product(id);
    return [p.sku, p.name, p.unit];
  };
  let rows = [[...item(row.product_id), row.qty]];
  let total = row.cents == null ? null : Math.abs(row.cents);
  if (tab === "fulfillment") {
    add("经办人",row.username);
    labels[3] = sale ? "本次出库" : "本次入库";
    rows = row.items.map(x=>[...item(x.product_id),x.qty]);
  } else if (tab === "production") {
    const p = product(row.product_id);
    add("生产成品", p.name);
    add("计划产量", row.qty + " " + p.unit);
    labels = ["原料编码", "原料名称", "单位", "总耗料"];
    rows = row.items.map(x => [...item(x.material_id), x.qty]);
  } else if (tab === "counts") {
    labels = ["商品编码", "商品名称", "单位", "账面", "实盘", "差异"];
    rows = [[...item(row.product_id), row.expected, row.actual, row.actual - row.expected]];
  } else if (tab === "payments") {
    labels = ["关联单据", "资金方向", "金额（元）"];
    rows = [[order.no, sale !== refund ? "收入" : "支出", money(total)]];
  } else if (tab === "sales" || tab === "purchases") {
    add("审批状态",row.approval);
    labels.push("单价（元）", "小计（元）", sale ? "已发" : "已收", "已退");
    total = 0;
    rows = row.items.map(x => {
      const price = Math.round(x.price * 100);
      total += price * x.qty;
      return [...item(x.product_id), x.qty, money(price), money(price * x.qty), x.fulfilled_qty,x.returned_qty];
    });
  }
  const cells = (type, values) => h("tr", values.map(x => h(type, String(x ?? "—"))));
  return h("div", { class: "paper" }, [
    h("div", { class: "mast" }, [h("b", "云仓 ERP"), row.no]),
    h("h2", titles[tab]),
    h("div", { class: "facts" }, meta),
    h("table", [
      h("thead", [cells("th", ["序号", ...labels])]),
      h("tbody", rows.map((r, i) => cells("td", [i + 1, ...r]))),
    ]),
    h("div", { class: "signoff" }, [
      total != null && h("div", { class: "amount" }, "合计　¥ " + money(total)),
      row.reason && h("p", "备注　" + row.reason),
      h("div", { class: "signatures" }, ["经办人", "复核人", "确认人"].map(t => h("div", t))),
    ]),
  ]);
}

// Vue text nodes keep product names, reasons and other user input out of HTML.
export function printDocument(tab, row, db) {
  const dialog = document.createElement("dialog");
  dialog.className = "preview-sheet";
  dialog.setAttribute("aria-label", "单据打印预览");
  render(h("div", [
    h("div", { class: "print-actions" }, [
      h("b", "打印预览 · A4"),
      h("button", { onClick: () => dialog.close() }, "关闭"),
      h("button", { class: "primary", onClick: () => window.print() }, "打印 / 另存 PDF"),
    ]),
    sheet(tab, row, db),
  ]), dialog);
  dialog.onclose = () => {
    render(null, dialog);
    dialog.remove();
  };
  document.body.append(dialog);
  dialog.showModal();
}
