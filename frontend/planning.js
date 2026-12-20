/** Project open obligations without modifying inventory or reserving stock. */
export function plan(db) {
  const byId = new Map();
  const warehouses = [...db.warehouses].sort((a,b)=>a.id-b.id);
  const key = (warehouse,product) => warehouse + ":" + product;
  for (const p of db.products) for (const wh of warehouses) {
    byId.set(key(wh.id,p.id),{
      p,wh,stock:0,reserved:0,available:0,receive:0,ship:0,output:0,input:0,pending:0,
      safety:0,transfers:[],transferQty:0,
    });
  }
  const row=(wh,id)=>byId.get(key(wh,id));
  for(const s of db.stocks){
    const r=row(s.warehouse_id,s.product_id);
    r.stock=s.qty;
    r.reserved=s.reserved??0;
    r.available=s.available??(s.qty-r.reserved);
  }
  for(const type of ["purchases","sales"]) for(const o of db[type]){
    if(["已取消","已发货","已入库"].includes(o.status)) continue;
    const field = o.approval==="已批准" ? (type==="purchases"?"receive":"ship")
      : o.approval==="待审批" && type==="purchases" ? "pending" : null;
    if(!field) continue;
    for(const i of o.items) row(o.warehouse_id,i.product_id)[field]+=Math.max(0,i.qty-(i.fulfilled_qty??0));
  }
  for(const o of db.production){
    if(!["待生产","生产中"].includes(o.status)) continue;
    row(o.warehouse_id,o.product_id).output+=o.qty;
    if(o.status==="待生产") for(const i of o.items) row(o.warehouse_id,i.material_id).input+=i.qty;
  }
  for(const p of db.products){
    const rows=warehouses.map(w=>row(w.id,p.id));
    let remaining=p.min_stock;
    for(const r of rows){
      r.net=r.stock+r.receive+r.output-r.ship-r.input;
      // Only suggest transfers from stock already on hand after local commitments.
      // Open sales include reserved units; subtract only uncovered sales from available.
      r.free=Math.max(0,r.available-Math.max(0,r.ship-r.reserved)-r.input);
    }
    // Retain forecast-only surplus first. Preserve movable stock for transfers.
    for(const r of rows){
      r.safety=Math.min(remaining,Math.max(0,r.net-r.free));
      remaining-=r.safety;
    }
    for(const r of rows){
      const kept=Math.min(remaining,r.free);
      r.safety+=kept;
      r.free-=kept;
      remaining-=kept;
    }
    rows[0].safety+=remaining;
    const donors=rows.filter(r=>r.free>0).sort((a,b)=>b.free-a.free);
    for(const r of rows){
      r.gap=Math.max(0,r.safety-r.net);
      let need=Math.max(0,r.gap-r.pending);
      for(const d of donors){
        if(!need) break;
        if(!d.free) continue;
        const qty=Math.min(need,d.free);
        r.transfers.push({from:d.wh,qty});
        r.transferQty+=qty;
        d.free-=qty;
        need-=qty;
      }
      r.buy=need;
    }
  }
  return [...byId.values()].sort((a,b)=>b.gap-a.gap || a.p.id-b.p.id);
}
