<script setup>
import {computed,ref} from "vue";
import {ChartColumn,Wallet,ShoppingCart,PackageOpen,Download} from "lucide-vue-next";
const props=defineProps({db:Object});
const today=new Date(Date.now()+8*3600000).toISOString().slice(0,10);
const start=ref(today.slice(0,7)+"-01"),end=ref(today),wh=ref(0);
const cash=n=>(n/100).toLocaleString("zh-CN",{minimumFractionDigits:2,maximumFractionDigits:2});
const inside=row=>(!wh.value||row.warehouse_id===wh.value)&&row.created_at.slice(0,10)>=start.value&&row.created_at.slice(0,10)<=end.value;
const bad=computed(()=>!start.value||!end.value||start.value>end.value);
const stats=computed(()=>{
  const db=props.db, months=new Map(), productSales=new Map(), customers=new Map();
  const totals=[0,0,0,0], counts=[0,0,0,0];
  const record=(row,i,amount)=>{
    const key=row.created_at.slice(0,7);
    if(!months.has(key))months.set(key,[0,0,0,0]);
    months.get(key)[i]+=amount;
    totals[i]+=amount;counts[i]++;
  };
  for(const [index,kind] of ["sales","purchases"].entries()){
    const orders=new Map(db[kind].map(r=>[r.id,r]));
    for(const r of orders.values()){
      if(!inside(r)||r.total_cents==null) continue;
      const net=r.total_cents-r.returned_cents;
      record(r,index,net);
      if(index===0){
        customers.set(r.partner_id,(customers.get(r.partner_id)||0)+net);
        for(const item of r.items){
          const qty=item.fulfilled_qty-(item.returned_qty||0);
          productSales.set(item.product_id,(productSales.get(item.product_id)||0)+qty*Math.round(item.price*100));
        }
      }
    }
    for(const p of db.payments){
      if(p.kind===kind&&inside({...p,warehouse_id:orders.get(p.order_id)?.warehouse_id}))record(p,index+2,p.cents);
    }
  }
  function ranking(values,table){
    const names=new Map(table.map(x=>[x.id,x.name]));
    return Array.from(values,([id,v])=>({name:names.get(id),v})).filter(x=>x.v>0).sort((a,b)=>b.v-a.v).slice(0,8);
  }
  return {totals,counts,months:[...months].sort(([a],[b])=>b.localeCompare(a)),
    ranks:[ranking(productSales,db.products),ranking(customers,db.customers)]};
});
const headings=["销售净额","采购净额","客户净收款","供应商净付款"];
function download(){
  const rows=[["月份",...headings,"收付净额"],...stats.value.months.map(([m,v])=>[m,...[...v,v[2]-v[3]].map(n=>(n/100).toFixed(2))])];
  const link=document.createElement("a");
  link.href=URL.createObjectURL(new Blob(["\ufeff"+rows.map(r=>r.join(",")).join("\r\n")],{type:"text/csv;charset=utf-8"}));
  link.download="经营月报-"+start.value+"-"+end.value+".csv"; link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),10000);
}
</script>
<template>
<div class="title"><h1>经营分析</h1><i/><button class="primary" :disabled="bad||!stats.months.length" @click="download"><Download/>下载月报</button></div>
<section class="card filters">
  <input type="date" v-model="start" aria-label="开始日期"/>至<input type="date" v-model="end" aria-label="结束日期"/>
  <select v-model="wh" aria-label="报表仓库"><option :value="0">全部仓库</option><option v-for="w in db.warehouses" :value="w.id">{{w.name}}</option></select>
  <button @click="start=today.slice(0,7)+'-01';end=today">本月</button>
  <button @click="start=today.slice(0,4)+'-01-01';end=today">本年</button>
</section>
<p v-if="bad" class="error">请选择有效的起止日期。</p>
<template v-else>
  <div class="stats">
    <section class="card metric" v-for="(title,i) in headings">
      <span><component :is="[ShoppingCart,PackageOpen,Wallet,ChartColumn][i]"/>{{title}}</span>
      <strong>¥ {{cash(stats.totals[i])}}</strong>
      <small>{{stats.counts[i]}} {{i<2?'张已履约订单':'笔收付记录'}}</small>
    </section>
  </div>
  <section class="card summary"><h3>月度明细<i/> <small>单位 · 元</small></h3>
    <div class="scroll"><table>
      <thead><tr><th>月份</th><th v-for="t in headings">{{t}}</th><th>收付净额</th></tr></thead>
      <tbody><tr v-for="[month,values] in stats.months"><td>{{month}}</td><td v-for="v in values">{{cash(v)}}</td><td>{{cash(values[2]-values[3])}}</td></tr></tbody>
    </table></div>
    <p v-if="!stats.months.length">所选期间没有已履约订单或收付记录。</p>
    <p>销售与采购按下单日期汇总已发货或已入库的部分，扣除截至当前的退货。收付款按登记日期统计并抵减退款，收付净额仅反映客户与供应商往来。</p>
  </section>
  <div class="rankings">
    <section class="card" v-for="(rows,i) in stats.ranks">
      <h3>{{i?'客户':'商品'}}销售净额排行<i/><small>前 8 名</small></h3>
      <div class="rank" v-for="(r,index) in rows"><b>{{index+1}}</b><div>{{r.name}}<div class="bar" :style="{width:(100*r.v/rows[0].v)+'%'}"/></div><strong>¥ {{cash(r.v)}}</strong></div>
      <p v-if="!rows.length">本期暂无净销售额。</p>
    </section>
  </div>
</template>
</template>
<style scoped>
.filters,.summary{margin-bottom:18px}
.filters{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.metric span,small,p{font-weight:400;color:#60748f}
.metric strong{display:block;font-size:clamp(18px,1.5vw,26px);margin:12px 0;overflow-wrap:anywhere}
.metric svg{color:#2b69ef}
.metric:nth-child(n+3) svg{color:#069f86}
.scroll{overflow:auto}
.rankings{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.rank{display:grid;grid-template-columns:22px minmax(0,1fr) auto;gap:14px;align-items:center;margin:20px 0;overflow-wrap:anywhere}
.rank b{color:#5274aa}
.bar{height:7px;border-radius:8px;margin-top:8px;background:#397bff}
.rankings section+section .bar{background:#10b39e}
.summary p{font-size:13px;line-height:1.7;margin-bottom:0}
@media(max-width:800px){.rankings{grid-template-columns:1fr}}
</style>
