<script setup>
import { computed, ref, watch } from "vue";
import { ShoppingCart, ArrowLeftRight, X, RefreshCw, Search } from "lucide-vue-next";
import { plan } from "./planning.js";

const props = defineProps({db:Object,run:Function,busy:Boolean,error:String});
const warehouse=ref(1), keyword=ref(""), mode=ref("all"), selected=ref([]);
const draft=ref(null), notice=ref("");
const all=computed(()=>plan(props.db).filter(r=>r.wh.id===warehouse.value));
const metrics=computed(()=>[
  ["all","全部商品",all.value.length],
  ["short","预计短缺",all.value.filter(r=>r.gap).length],
  ["move","可调入",all.value.filter(r=>r.transferQty).length],
  ["buy","建议采购",all.value.filter(r=>r.buy).length],
]);
const rows=computed(()=>all.value.filter(r=>
  (mode.value==="all" || (mode.value==="short"?r.gap:mode.value==="move"?r.transferQty:r.buy)) &&
  (r.p.name+" "+r.p.sku).toLowerCase().includes(keyword.value.trim().toLowerCase())
));
const eligible=computed(()=>rows.value.filter(r=>r.buy>0));
const checked=computed(()=>eligible.value.filter(r=>selected.value.includes(r.p.id)));
watch([warehouse,keyword,mode,()=>props.db],()=>{
  selected.value=[];
  draft.value=null;
});
function order(){
  notice.value="";
  draft.value={supplier:"",items:checked.value.map(r=>({row:r,qty:r.buy,price:""}))};
}
const total=computed(()=>draft.value?.items.reduce((s,x)=>s+x.qty*Math.round(x.price*100),0)/100||0);
async function save(){
  const {supplier,items}=draft.value;
  if(await props.run("purchases",{partner_id:supplier,warehouse_id:warehouse.value,
      items:items.map(i=>({product_id:i.row.p.id,qty:i.qty,price:i.price}))})){
    notice.value=props.db.approval_enabled?"采购单已提交，请在审批中心审核。":"采购单已生成，请在采购订单中查看。";
    draft.value=null;
  }
}
async function transfer(r,t){
  if(!confirm("立即将 "+r.p.name+" "+t.qty+r.p.unit+" 从"+t.from.name+"调入"+r.wh.name+"？"))return;
  notice.value="";
  if(await props.run("transfers",{from_id:t.from.id,to_id:r.wh.id,product_id:r.p.id,qty:t.qty})){
    notice.value="调拨已完成，库存与补货建议已更新。";
  }
}
</script>

<template>
  <div class="title"><h1>补货计划</h1><i/>
    <button :disabled="busy" @click="notice='';run()"><RefreshCw/>重新计算</button>
    <select v-model="warehouse" aria-label="计划仓库"><option v-for="w in db.warehouses" :value="w.id">{{w.name}}</option></select>
  </div>
  <div class="stats">
    <button v-for="[key,label,n] in metrics" :class="['card',{chosen:mode===key}]" @click="mode=key">
      <div>{{label}}<strong>{{n}} <small>种</small></strong></div>
    </button>
  </div>
  <section class="card">
    <h3 class="tools"><Search/><input v-model="keyword" placeholder="搜索商品名称或编码"/><i/>
      <button class="primary" :disabled="busy||!checked.length" @click="order"><ShoppingCart/>生成采购单（{{checked.length}}）</button>
    </h3>
    <p v-if="notice" class="ok">{{notice}}</p>
    <p v-if="error&&!draft" class="error">{{error}}</p>
    <p v-if="all.some(r=>r.pending)" class="warn">本仓有待审批采购，已从采购建议中扣除相应数量，请及时跟进审批。</p>
    <div class="scroll">
      <table>
        <thead><tr>
          <th><input type="checkbox" aria-label="全选建议采购" :disabled="!eligible.length"
            :checked="checked.length>0&&checked.length===Math.min(100,eligible.length)"
            @change="selected=$event.target.checked?eligible.slice(0,100).map(r=>r.p.id):[]"/></th>
          <th>商品 / 单位</th><th>实存 / 可用</th><th>待入库</th><th>待发货</th><th>待完工</th><th>待领料</th>
          <th>预计结存</th><th>安全分配</th><th>缺口</th><th>待审采购</th><th>建议调入</th><th>建议采购</th>
        </tr></thead>
        <tbody><tr v-for="r in rows" :key="r.p.id">
          <td><input type="checkbox" :aria-label="r.p.name" v-model="selected" :value="r.p.id"
            :disabled="!r.buy||(!selected.includes(r.p.id)&&checked.length>=100)"/></td>
          <td>{{r.p.name}}<small>{{r.p.sku}} · {{r.p.unit}}</small></td>
          <td>{{r.stock}} / {{r.available}}<small v-if="r.reserved">预留 {{r.reserved}}</small></td><td>{{r.receive}}</td><td>{{r.ship}}</td><td>{{r.output}}</td><td>{{r.input}}</td>
          <td>{{r.net}}</td><td>{{r.safety}}</td><td><b v-if="r.gap" class="warn">{{r.gap}}</b><template v-else>—</template></td>
          <td>{{r.pending||"—"}}</td>
          <td>
            <button v-for="t in r.transfers" :disabled="busy" @click="transfer(r,t)">
              <ArrowLeftRight/>{{t.from.name}} · {{t.qty}}
            </button>
            <template v-if="!r.transferQty">—</template>
          </td>
          <td><b v-if="r.buy" class="buy">{{r.buy}}</b><template v-else>—</template></td>
        </tr></tbody>
      </table>
    </div>
    <p v-if="!rows.length">当前筛选条件下没有商品。</p>
    <p>预计结存 = 现存 + 已批准待入库 − 已批准待发货 + 待完工 − 待领料。待发货包含已预留数量，预计结存按实存计算，生产中工单已领料。</p>
    <details><summary>安全库存与补货建议如何计算？</summary>
      <p>每种商品的安全库存只分配一次。优先用预计正结存中尚未到货的部分覆盖，再按仓库编号从小到大分配现有余量，不足部分计入主仓。</p>
      <p>缺口 = 安全分配 − 预计结存，最低为零。扣除本仓待审采购，再从其他仓已扣除本地需求与安全分配的现货中建议调拨，剩余缺口建议采购。可调量按目标仓编号依次分配，未锁定实物。</p>
      <p>建议基于最近一次刷新。提交前请核对待审单及实际库存，每张采购单最多 100 种商品。点击调入建议并确认后立即调拨。</p>
    </details>
  </section>
  <div class="overlay" v-if="draft">
    <form class="card replenish" @submit.prevent="save">
      <h3>生成采购单 · {{checked[0]?.wh.name}}<i/><button type="button" aria-label="关闭" @click="draft=null"><X/></button></h3>
      <label>供应商<select v-model="draft.supplier" required><option value="" disabled>请选择供应商</option>
        <option v-for="s in db.suppliers" :value="s.id">{{s.name}}</option></select></label>
      <div class="scroll"><table>
        <thead><tr><th>商品</th><th>建议</th><th>采购数量</th><th>单价（元）</th><th>小计（元）</th></tr></thead>
        <tbody><tr v-for="item in draft.items" :key="item.row.p.id">
          <td>{{item.row.p.name}}</td><td>{{item.row.buy}}</td>
          <td><input type="number" min="1" max="1000000000" v-model="item.qty" required aria-label="采购数量"/></td>
          <td><input type="number" min="0" max="1000000000" step="0.01" v-model="item.price" required aria-label="采购单价"/></td>
          <td>{{(item.qty*Math.round(item.price*100)/100).toFixed(2)}}</td>
        </tr></tbody>
      </table></div>
      <p v-if="error" class="error">{{error}}</p>
      <p>合计 ¥ {{total.toFixed(2)}} · {{db.approval_enabled?"提交后进入审批中心":"审批已关闭，提交后待入库"}}</p>
      <button class="primary" :disabled="busy">确认生成采购单</button>
    </form>
  </div>
</template>
<style scoped>
.stats button {padding:18px;justify-content:flex-start}
.stats button.chosen{border-color:#3574ed;background:#eef5ff;color:#235fcc}
.stats button strong{margin-top:6px;font-size:24px}
.stats small{font-size:12px;color:#71839e}
.tools{flex-wrap:wrap}
.scroll{overflow:auto}
th,td{padding:12px 8px}
td small{display:block;color:#7388a3;margin-top:4px}
td button{padding:2px;gap:4px}
input[type=checkbox]{max-width:none;accent-color:#2765e7}
.buy,summary{color:#2765e7}
summary{cursor:pointer;font-size:13px}
p{font-size:13px;line-height:1.7}
.ok{color:#00866f}
.replenish{width:min(760px,94vw)!important}
.replenish td input{width:110px;max-width:none}
</style>
