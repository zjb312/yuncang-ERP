import { test } from "node:test";
import assert from "node:assert/strict";
import { plan } from "./planning.js";

function fixture(){
  return {
    warehouses:[{id:3},{id:2},{id:1}],products:[{id:1,min_stock:10}],
    stocks:[{warehouse_id:2,product_id:1,qty:15}],
    purchases:[],sales:[],production:[],
  };
}
function order(warehouse_id,qty,fulfilled_qty=0,approval="已批准",status="待发货"){
  return {warehouse_id,status,approval,items:[{product_id:1,qty,fulfilled_qty}]};
}

test("shared reserve and donor allocation",()=>{
  const db=fixture();
  db.sales.push(order(1,6,2),order(3,6));
  const rows=plan(db);
  assert.equal(rows.reduce((s,r)=>s+r.safety,0),10);
  assert.equal(rows.reduce((s,r)=>s+r.transferQty,0),5);
  assert.equal(rows.reduce((s,r)=>s+r.buy,0),5);
  assert.equal(rows.find(r=>r.wh.id===1).transferQty,4);
});
test("remaining receipts, pending orders and cancelled orders",()=>{
  const db=fixture();
  db.stocks=[];
  db.purchases.push(order(1,8,5,"已批准","部分入库"),order(1,6,0,"待审批"),order(1,100,0,"已批准","已取消"));
  db.sales.push(order(1,10,0,"已驳回"));
  const r=plan(db)[0];
  assert.deepEqual([r.receive,r.pending,r.gap,r.buy],[3,6,7,1]);
});
test("open production counts output but only unissued materials",()=>{
  const db=fixture();
  db.products.push({id:2,min_stock:0});
  for (const status of ["待生产","生产中","已完工","已取消"]){
    db.production.push({warehouse_id:2,product_id:2,qty:4,status,items:[{material_id:1,qty:8}]});
  }
  const rows=plan(db);
  assert.equal(rows.find(r=>r.p.id===2&&r.wh.id===2).output,8);
  assert.equal(rows.find(r=>r.p.id===1&&r.wh.id===2).input,8);
  assert.equal(rows[0].buy,3);
});
test("sales reserves count once and never become transfer stock",()=>{
  const db=fixture();
  db.products[0].min_stock=0;
  Object.assign(db.stocks[0],{reserved:8,available:7});
  db.sales.push(order(2,12,2),order(1,6));
  const rows=plan(db);
  const donor=rows.find(r=>r.wh.id===2);
  assert.deepEqual([donor.net,donor.available,donor.reserved],[5,7,8]);
  assert.equal(rows[0].transferQty,5);
  assert.equal(rows[0].buy,1);
});
