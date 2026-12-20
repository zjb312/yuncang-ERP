<script setup>
import {computed, onMounted, ref} from "vue";
import {ArrowUpRight, X} from "lucide-vue-next";
const props=defineProps({product:Object,db:Object});
const emit=defineEmits(["close","reserve"]);
const dialog=ref();
onMounted(()=>dialog.value.focus());
const rows=computed(()=>props.db.warehouses.map(w=>{
  const s=props.db.stocks.find(r=>r.product_id===props.product.id && r.warehouse_id===w.id);
  return {...w,qty:s?.qty||0,reserved:s?.reserved||0,available:s?.available??s?.qty??0};
}));
const holds=computed(()=>props.db.sales.flatMap(order=>{
  const line=order.items.find(i=>i.product_id===props.product.id);
  if(!line?.reserved_qty)return [];
  return [{order,line,warehouse:rows.value.find(w=>w.id===order.warehouse_id)?.name,
    customer:props.db.customers.find(c=>c.id===order.partner_id)?.name}];
}));
const reserved=computed(()=>rows.value.reduce((a,r)=>a+r.reserved,0));
</script>
<template>
  <div class="overlay" @click.self="emit('close')" @keydown.esc="emit('close')">
    <section class="card stock-panel" ref="dialog" tabindex="-1" role="dialog" aria-modal="true" aria-label="库存明细">
      <h3>{{product.name}} <small>{{product.sku}}</small><i/><button aria-label="关闭" @click="emit('close')"><X/></button></h3>
      <div class="figures">
        <div>实存（{{product.unit}}）<b>{{product.stock}}</b></div>
        <div>已预留<b>{{reserved}}</b></div>
        <div>可用库存<b>{{product.stock-reserved}}</b></div>
      </div>
      <h4>各仓结存</h4>
      <div class="scroll"><table><thead><tr><th>仓库</th><th>实存</th><th>已预留</th><th>可用</th><th>可用占比</th></tr></thead>
        <tbody><tr v-for="r in rows" :key="r.id"><td>{{r.name}}</td><td>{{r.qty}}</td><td>{{r.reserved}}</td><td>{{r.available}}</td>
          <td><div class="track"><div :style="{width:(r.qty?r.available/r.qty*100:0)+'%'}"></div></div></td>
        </tr></tbody>
      </table></div>
      <h4>预留来源 · {{holds.length}} 张订单</h4>
      <div v-if="holds.length" class="scroll"><table>
        <thead><tr><th>销售单号</th><th>客户</th><th>仓库</th><th>预留</th><th>其中已拣</th></tr></thead>
        <tbody><tr v-for="h in holds" :key="h.order.id">
          <td><button @click="emit('reserve',h.order)">{{h.order.no}} <ArrowUpRight/></button></td>
          <td>{{h.customer}}</td><td>{{h.warehouse}}</td><td>{{h.line.reserved_qty}}</td><td>{{h.line.picked_qty}}</td>
        </tr></tbody>
      </table></div>
      <p v-else>该商品目前没有销售订单占用库存。</p>
      <p>已拣货数量包含在预留中。发货后才扣减实存。</p>
    </section>
  </div>
</template>
<style scoped>
.stock-panel{width:min(760px,94vw);max-height:90dvh;overflow:auto;outline:0}
h3{overflow-wrap:anywhere}
.figures{display:grid;grid-template-columns:repeat(3,1fr);padding:18px 0;background:#f4f7fb;border-radius:8px;font-size:13px;color:#63728e}
.figures div{padding:0 16px}
.figures div+div{border-left:1px solid #dae2ed}
b{display:block;font-size:24px;color:#183253;margin-top:5px}
.figures div:last-child b{color:#08766a}
.track{height:6px;background:#e8edf3;min-width:75px;border-radius:4px;overflow:hidden}
.track div{background:#189b88;height:100%;transform-origin:left;animation:extend .4s ease-out}
@keyframes extend{from{transform:scaleX(0)}}
p{font-size:13px;margin-bottom:0}
@media(max-width:600px){.figures div{padding:0 7px}.figures{font-size:12px}b{font-size:19px}}
</style>
