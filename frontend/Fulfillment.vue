<script setup>
import { computed, ref } from "vue";
import { Printer, X } from "lucide-vue-next";
import { printDocument } from "./print.js";

const props = defineProps({ order:Object, tab:String, db:Object, busy:Boolean, run:Function, error:String });
const emit = defineEmits(["close"]);
const {order,tab,db} = props;
const sale = tab === "sales";
const action = sale ? "发货" : "入库";
const warehouse = db.warehouses.find(w => w.id === order.warehouse_id);
const partner = db[sale ? "customers" : "suppliers"].find(p => p.id === order.partner_id);
const editable = order.approval === "已批准" && ["待发货","待入库","部分发货","部分入库"].includes(order.status);
const product = id => db.products.find(p => p.id === id);
const note = ref("");
const reference = crypto.randomUUID();
const balance = id => db.stocks.find(s=>s.product_id===id && s.warehouse_id===order.warehouse_id);
const rows = ref(order.items.map(i => ({
  ...i, count: 0, left: i.qty - i.fulfilled_qty,
  stock: balance(i.product_id)?.qty ?? 0,
  usable: (balance(i.product_id)?.available ?? balance(i.product_id)?.qty ?? 0) + (i.reserved_qty ?? 0),
})));
const limit = row => sale ? Math.min(row.left,row.usable) : row.left;
const items = computed(() => rows.value.filter(r=>r.count>0).map(r=>({product_id:r.product_id,qty:r.count})));
const amount = computed(() => (rows.value.reduce((v,r)=>v + Math.round(r.price*100)*r.count,0)/100).toFixed(2));
function printBatch(batch) {
  printDocument("fulfillment", {...batch,kind:tab,order_id:order.id,warehouse_id:order.warehouse_id,reason:batch.note},db);
}
async function save() {
  if(!editable || !items.value.length || props.busy) return;
  const path = tab + "/" + order.id + (sale ? "/ship" : "/receive");
  if(await props.run(path,{items:items.value,reference,note:note.value})) emit("close");
}
</script>

<template>
  <div class="overlay">
    <form class="card fulfillment" @submit.prevent="save">
      <h3>履约明细 · {{order.no}}<i/><button type="button" aria-label="关闭" :disabled="busy" @click="emit('close')"><X/></button></h3>
      <div class="entry-body">
      <div class="info">
        <div><small>{{sale?"客户":"供应商"}}</small>{{partner?.name}}</div>
        <div><small>{{sale?"发货仓库":"收货仓库"}}</small>{{warehouse?.name}}</div>
        <div><small>审批状态</small>{{order.approval}}</div>
        <div><small>履约状态</small>{{order.status}}</div>
      </div>
      <h4>商品明细<i/><button type="button" v-if="editable" @click="rows.forEach(r=>r.count=limit(r))">填入可{{action}}数量</button></h4>
      <div class="scroll">
        <table>
          <thead><tr><th>商品</th><th>订购</th><th>已{{action}}</th><th>已退</th><th>未履约</th><th>{{sale?"本单可用":"仓库实存"}}</th><th v-if="editable">本次数量</th></tr></thead>
          <tbody>
            <tr class="batch-row" v-for="r in rows" :key="r.product_id">
              <td>{{product(r.product_id)?.name}}<small>{{product(r.product_id)?.sku}} · {{product(r.product_id)?.unit}}</small></td>
              <td>{{r.qty}}</td><td>{{r.fulfilled_qty}}</td><td>{{r.returned_qty||0}}</td>
              <td>{{r.left}}</td><td :class="{error:sale && r.usable<r.left}">{{sale?r.usable:r.stock}}<small v-if="sale">预留 {{r.reserved_qty||0}} · 已拣 {{r.picked_qty||0}}</small></td>
              <td v-if="editable"><input type="number" v-model="r.count" min="0" :max="limit(r)" :disabled="!limit(r)" :aria-label="product(r.product_id)?.name+'本次数量'" /></td>
            </tr>
          </tbody>
        </table>
      </div>
      <template v-if="editable">
        <small class="note">本次只处理数量大于零的商品。{{sale?"本单可用量包含本单预留，不含其他订单预留。":""}}</small>
        <label>本批备注<input placeholder="可填写运单号、送货单号或说明" v-model.trim="note" maxlength="100"/></label>
      </template>
      <section class="history">
        <h4>{{action}}记录</h4>
        <p v-if="!order.fulfillments?.length">{{rows.some(r=>r.fulfilled_qty) ? "历史订单未记录批次，已履约数量见上表。" : "暂无批次记录"}}</p>
        <article v-for="batch in order.fulfillments" :key="batch.id">
          <div class="flex"><strong>{{batch.no}}</strong>{{batch.created_at}}　经办人 {{batch.username}}<i/>
            <button type="button" @click="printBatch(batch)"><Printer/>打印批次</button>
          </div>
          <div v-for="line in batch.items" :key="line.product_id">{{product(line.product_id)?.name}} × {{line.qty}} {{product(line.product_id)?.unit}}</div>
          <small v-if="batch.note">备注　{{batch.note}}</small>
        </article>
      </section>
      </div>
      <div class="entry-footer" v-if="editable">
        <p class="error" role="alert" v-if="error">{{error}}</p>
        <div class="flex order-total">本批 {{items.length}} 种商品<i/>本批金额<strong>¥ {{amount}}</strong></div>
        <div class="form-actions">
          <button type="button" :disabled="busy" @click="emit('close')">取消</button>
          <button class="primary" :disabled="!items.length||busy">确认本批{{action}}</button>
        </div>
      </div>
    </form>
  </div>
</template>
<style scoped>
form.fulfillment{width:min(940px,96vw)}
.info{display:grid;grid-template-columns:1.45fr 1fr 1fr 1fr;gap:16px;border-bottom:1px solid #e4e8ef;padding-bottom:21px;overflow-wrap:anywhere}
.info small,td small{display:block;margin:0 0 6px;font-size:12px;color:#718099}
td small{margin:4px 0 0}
.scroll{overflow:auto}
td input{width:94px;max-width:none}
h4{display:flex;align-items:center;margin:16px 0 12px;font-size:14px}
.note,article small{display:block;margin-top:10px;color:#65748b;font-size:13px}
.history{border-top:1px solid #e4e8ef;margin-top:20px}
.history p{font-size:13px;margin-bottom:0}
.history article{padding:10px 16px 15px;background:#f6f8fa;margin-bottom:10px;line-height:1.8;overflow-wrap:anywhere;border-radius:6px}
.history .flex{flex-wrap:wrap;color:#536985;margin-bottom:6px}
.history strong{color:#182231}
@media(max-width:640px){
  .info{grid-template-columns:1fr 1fr}
  .scroll :is(td,th):last-child{position:sticky;right:0;box-shadow:-3px 0 6px #1522390a}
  .scroll td:last-child{background:white}
  td input{width:72px}
}
</style>
