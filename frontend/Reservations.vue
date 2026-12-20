<script setup>
import {computed, ref, watch} from "vue";
import {Printer, RefreshCw, X, PackageCheck, ChevronRight} from "lucide-vue-next";

const props=defineProps({db:Object,run:Function,busy:Boolean,error:String,initialOrder:Number});
defineEmits(["ship"]);
const selected=ref(props.initialOrder), query=ref(""), wh=ref(0), filter=ref("全部");
const draft=ref(null), notice=ref(""), preview=ref();
function reset(){query.value="";wh.value=0;filter.value="全部"}
watch(()=>props.initialOrder,id=>{reset();selected.value=id});
const names={ship:"发货扣减",cancel:"取消释放",reserve:"分配库存",pick:"确认拣货",release:"释放预留"};
const confirmation={reserve:"确认预留",pick:"登记拣货",release:"确认释放"};
const hints={
  reserve:"本次数量已按可用库存填入，可调小或填零跳过。预留后其他订单不能占用该库存。",
  pick:"核对实物后填写已拣数量。拣货不扣减库存，确认发货时才出库。",
  release:"优先释放未拣数量。如涉及已拣商品，请先将实物归位。",
};
const index=rows=>new Map(rows.map(r=>[r.id,r]));
const orders=computed(()=>{
  const db=props.db, goods=index(db.products), places=index(db.warehouses), clients=index(db.customers);
  const balances=new Map(db.stocks.map(s=>[s.warehouse_id+"/"+s.product_id,s]));
  return db.sales.filter(o=>o.approval==="已批准"&&["待发货","部分发货"].includes(o.status)).map(order=>{
    const rows=order.items.map(i=>{
      const available=balances.get(order.warehouse_id+"/"+i.product_id)?.available??0;
      const left=i.qty-i.fulfilled_qty, reserved=i.reserved_qty, picked=i.picked_qty;
      return {p:goods.get(i.product_id),left,available,reserved,picked,
        reserve:Math.min(left-reserved,available),pick:reserved-picked,release:reserved,
        gap:Math.max(0,left-reserved-available)};
    }).filter(r=>r.left>0);
    const ready=rows.every(r=>r.picked===r.left);
    const short=rows.some(r=>r.gap);
    const partialPick=!ready&&rows.some(r=>r.picked>0);
    const state=ready?"已拣齐":rows.some(r=>r.reserve)?"待分配":rows.some(r=>r.pick)?"待拣货":"待补货";
    return {order,rows,short,state,partialPick,place:places.get(order.warehouse_id)?.name,client:clients.get(order.partner_id)?.name};
  });
});
const matched=computed(()=>orders.value.filter(x=>(!wh.value||x.order.warehouse_id===wh.value)&&
  [x.order.no,x.client,...x.rows.flatMap(r=>[r.p.name,r.p.sku])].join(" ").toLowerCase().includes(query.value.trim().toLowerCase())));
const match=(x,k)=>k==="全部"||(k==="有缺口"?x.short:x.state===k);
const list=computed(()=>matched.value.filter(x=>match(x,filter.value)));
const current=computed(()=>list.value.find(x=>x.order.id===selected.value)||list.value[0]);
const toPick=computed(()=>current.value?.rows.filter(r=>r.pick>0)||[]);
function open(action){
  const x=current.value;
  selected.value=x.order.id;
  notice.value="";
  draft.value={action,id:x.order.id,no:x.order.no,version:x.order.reservation_version,rows:x.rows.filter(r=>r[action]>0).map(r=>({...r,qty:r[action]}))};
}
async function save(){
  const {action,id,no,rows,version}=draft.value;
  const items=rows.filter(r=>r.qty>0).map(r=>({product_id:r.p.id,qty:r.qty}));
  if(!items.length||props.busy)return;
  if(await props.run("sales/"+id+"/"+action,{items,version})){
    notice.value=no+" · "+names[action]+"已完成";
    draft.value=null;
    filter.value="全部";
  }
}
function print(){window.print()}
</script>

<template>
  <div class="title"><h1>预留与拣货</h1><i/><button :disabled="busy" @click="notice='';run()"><RefreshCw/>刷新库存</button></div>
  <section class="card allocation">
    <div class="tools">
      <button v-for="k in ['全部','待分配','待拣货','已拣齐','有缺口']" :class="{active:filter===k}" @click="filter=k">{{k}} {{matched.filter(x=>match(x,k)).length}}</button>
      <i/><input v-model="query" placeholder="搜索单号、客户或商品"/>
      <select v-model="wh" aria-label="发货仓库"><option :value="0">全部仓库</option><option v-for="w in db.warehouses" :value="w.id">{{w.name}}</option></select>
    </div>
    <p class="error" v-if="error&&!draft">{{error}}</p>
    <p v-if="notice" class="success" role="status">{{notice}}</p>
    <div v-if="current" class="layout">
      <div class="queue">
        <button v-for="x in list" :key="x.order.id" :class="{chosen:x.order.id===current.order.id}" @click="selected=x.order.id;notice=''">
          <div><strong>{{x.order.no}}</strong><small>{{x.client}} · {{x.place}}</small>
          <span><b>{{x.state}}</b><small v-if="x.partialPick" style="margin:0">部分已拣</small><em v-if="x.short&&x.state!=='待补货'">有缺口</em></span></div>
          <i/><ChevronRight/>
        </button>
      </div>
      <section class="detail" :key="current.order.id">
        <h3><PackageCheck/>{{current.order.no}}<i/><button :disabled="!toPick.length" @click="preview.showModal()"><Printer/>打印拣货单</button></h3>
        <div class="meta">{{current.client}}　·　{{current.place}}　·　{{current.order.status}}　·　{{current.partialPick?"部分已拣":current.state}}　·　{{current.order.created_at}}</div>
        <div class="scroll"><table>
          <thead><tr><th>商品 / 单位</th><th>待发</th><th>仓库可用</th><th>本单预留</th><th>已拣</th><th>缺口</th></tr></thead>
          <tbody><tr v-for="r in current.rows" :key="r.p.id">
            <td>{{r.p.name}}<small>{{r.p.sku}} · {{r.p.unit}}</small></td>
            <td>{{r.left}}</td><td>{{r.available}}</td>
            <td>{{r.reserved}}<div class="track"><div :style="{width:r.reserved/r.left*100+'%'}"></div></div></td>
            <td>{{r.picked}}</td><td><b v-if="r.gap" class="warn">{{r.gap}}</b><template v-else>—</template></td>
          </tr></tbody>
        </table></div>
        <p>可用数量已扣除全部预留。已拣数量包含在本单预留中，缺口按本单待发量减去本单预留和仓库可用量计算。</p>
        <div class="tools">
          <button v-for="action in ['reserve','pick','release']" :disabled="busy||!current.rows.some(r=>r[action])" @click="open(action)" :class="{primary:action==='reserve'}">{{names[action]}}</button>
          <i/><button class="primary" :disabled="busy||!current.rows.some(r=>r.available+r.reserved>0)" @click="$emit('ship',current.order)">发货<ChevronRight/></button>
        </div>
        <p>拣货单仅列出已预留且尚未拣货的商品。发货时优先扣除已拣数量，也可直接使用未预留的可用库存。</p>
        <section v-if="current.order.reservation_history?.length">
          <h3>操作记录</h3>
          <div v-for="r in [...current.order.reservation_history].sort((a,b)=>b.id-a.id)" :key="r.id" class="event">
            <strong>{{names[r.action]}}</strong>　{{r.username}}　{{r.created_at}}
            <small v-for="i in r.items">{{db.products.find(p=>p.id===i.product_id)?.name}} × {{i.qty}}</small>
          </div>
        </section>
      </section>
    </div>
    <p v-else>暂无符合条件的已批准待发订单。<button @click="reset">清除筛选</button></p>
  </section>
  <div v-if="draft" class="overlay">
    <form class="card reserve-form" @submit.prevent="save" @keydown.esc="!busy&&(draft=null)">
      <h3>{{names[draft.action]}} · {{draft.no}}<i/><button type="button" aria-label="关闭" :disabled="busy" @click="draft=null"><X/></button></h3>
      <p>{{hints[draft.action]}}</p>
      <div class="scroll"><table>
        <thead><tr><th>商品</th><th>上限</th><th>本次数量</th></tr></thead>
        <tbody><tr v-for="r in draft.rows" :key="r.p.id">
          <td>{{r.p.name}}<small>{{r.p.sku}}</small></td><td>{{r[draft.action]}} {{r.p.unit}}</td>
          <td><input type="number" v-model="r.qty" required min="0" :max="r[draft.action]" :aria-label="r.p.name+'数量'"/></td>
        </tr></tbody>
      </table></div>
      <p v-if="error" class="error">{{error}}</p>
      <button class="primary" :disabled="busy||!draft.rows.some(r=>r.qty>0)">{{confirmation[draft.action]}}</button>
    </form>
  </div>
  <Teleport to="body">
    <dialog ref="preview" class="preview-sheet">
      <template v-if="current">
        <div class="print-actions"><b>A4 打印预览</b><button @click="preview.close()">关闭</button><button class="primary" @click="print">打印 / 另存 PDF</button></div>
        <div class="paper">
          <div class="mast"><b>云仓 ERP</b>{{current.order.no}}</div><h2>销售拣货单</h2>
          <div class="facts"><div>仓库　{{current.place}}</div><div>客户　{{current.client}}</div></div>
          <table><thead><tr><th>商品编码</th><th>条码</th><th>商品</th><th>单位</th><th>待拣</th><th>实拣</th></tr></thead>
          <tbody><tr v-for="r in toPick"><td>{{r.p.sku}}</td><td>{{r.p.barcode||'—'}}</td><td>{{r.p.name}}</td><td>{{r.p.unit}}</td><td>{{r.pick}}</td><td></td></tr></tbody></table>
          <div class="signatures"><div>拣货人</div><div>复核人</div><div>日期</div></div>
        </div>
      </template>
    </dialog>
  </Teleport>
</template>

<style scoped>
.tools{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.tools button{padding:9px 12px;font-size:13px}
.tools input{width:215px}
.layout{margin-top:18px;border-top:1px solid #e6eaf1;display:grid;grid-template-columns:252px minmax(0,1fr)}
.queue{padding:16px 14px 0 0;border-right:1px solid #e6eaf1;max-height:65vh;overflow:auto}
.queue button{width:100%;padding:14px;text-align:left;color:#273855;border:1px solid transparent}
.queue button.chosen{border-color:#c6d8fd;background:#eff5ff;color:#234ca9}
.queue button:hover svg{transform:translateX(3px)}
.queue svg{transition:transform .2s}
.queue small,td small{display:block;color:#748197;font-size:12px;margin-top:6px}
.queue span{font-size:12px;margin-top:9px}
.queue em{color:#a65812}
.detail{padding:24px 0 10px 22px;min-width:0;animation:view-in .24s both}
.detail h3{flex-wrap:wrap;margin-bottom:10px}
.detail h3>svg{color:#2658d5}
.meta,.detail p{font-size:13px;color:#67768d;line-height:1.8;margin:14px 0}
.detail .tools{margin-top:24px}
.track{background:#e2ebfc;height:4px;margin-top:5px;border-radius:3px}
.track div{height:100%;background:#2658d5;border-radius:3px;transition:width .28s}
.event{padding:10px 0;border-top:1px solid #edf1f6;font-size:13px;color:#53647b}.event small{display:block;margin-top:6px}
.success{color:#087563}
.overlay form.reserve-form{width:min(660px,95vw)}
.reserve-form td input{width:112px;max-width:none}
@media(max-width:1050px){
.layout{display:block}
.queue{display:flex;gap:6px;border:none;overflow-x:auto;padding:12px 0}
.queue button{min-width:207px;width:auto}
.detail{padding:8px 0}
}
</style>
