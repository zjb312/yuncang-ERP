<script setup>
import { computed, ref, watch, nextTick } from "vue";
import { ScanBarcode, Printer, Trash2, Plus, Barcode } from "lucide-vue-next";
import JsBarcode from "jsbarcode";

const props=defineProps({db:Object,run:Function,busy:Boolean,error:String});
const wh=ref(1),direction=ref("in"),reason=ref(""),entry=ref(""),lines=ref([]);
const selected=ref(props.db.products[0]?.id),custom=ref(""),message=ref(""),warning=ref("");
const field=ref(),label=ref(),dialog=ref(),paper=ref();
const reference=ref(crypto.randomUUID());
const active=computed(()=>props.db.products.find(p=>p.id===selected.value));
const balance=id=>props.db.stocks.find(s=>s.product_id===id&&s.warehouse_id===wh.value);
const stock=id=>balance(id)?.qty??0;
const usable=id=>balance(id)?.available??stock(id);
const product=id=>props.db.products.find(p=>p.id===id);
const recent=computed(()=>props.db.movements.filter(m=>m.warehouse_id===wh.value&&m.reason.startsWith("扫码")).slice(0,8));
const shortage=computed(()=>direction.value==="out" && lines.value.some(r=>r.qty>usable(r.product_id)));
const valid=computed(()=>/^[!-~]{1,64}$/.test(custom.value));
function draw(el) {
  if(el && valid.value) JsBarcode(el,custom.value,{format:"CODE128",height:55,width:2,fontSize:16,margin:10});
}
watch(active,p=>{custom.value=p?.barcode||p?.sku||""},{immediate:true});
watch([custom,label],()=>draw(label.value),{flush:"post"});
function printPage(){ window.print() }
function printLabel(){
  draw(paper.value);
  dialog.value.showModal();
}
function add(){
  const code=entry.value.trim();
  warning.value=message.value="";
  if(!code)return;
  const p=props.db.products.find(x=>[x.sku,x.barcode].some(v=>v&&v.toLowerCase()===code.toLowerCase()));
  if(!p){warning.value="未识别条码，请先绑定商品或检查商品编码";field.value.select();return}
  const row=lines.value.find(x=>x.product_id===p.id);
  if(row) row.qty++;
  else if(lines.value.length<100)lines.value.push({product_id:p.id,qty:1,code});
  else {warning.value="每批最多 100 种商品";return}
  entry.value="";selected.value=p.id;field.value.focus();
}
async function bind(){
  if(!valid.value)return;
  warning.value=message.value="";
  if(await props.run("barcodes",{product_id:selected.value,code:custom.value}))message.value="条码已保存，商品编码仍可使用";
}
async function submit(){
  if(!lines.value.length||shortage.value||props.busy)return;
  warning.value=message.value="";
  if(!confirm("确认在"+props.db.warehouses.find(w=>w.id===wh.value).name+(direction.value==="in"?"入库":"出库")+lines.value.length+" 种商品？"))return;
  if(await props.run("scans",{warehouse_id:wh.value,direction:direction.value,reason:reason.value,reference:reference.value,items:lines.value})){
    message.value="已完成本批次，库存流水已更新";lines.value=[];reason.value="";reference.value=crypto.randomUUID();
    await nextTick();field.value.focus();
  }
}
</script>
<template>
  <div class="title"><h1>扫码出入库</h1><i/>支持键盘式扫码枪或手动输入</div>
  <div class="scan-grid">
    <section class="card">
      <h3><ScanBarcode/>批量登记<i/>
        <select aria-label="作业仓库" v-model="wh"><option v-for="w in db.warehouses" :value="w.id">{{w.name}}</option></select>
      </h3>
      <div class="switch"><button v-for="(v,k) in {in:'扫码入库',out:'扫码出库'}" :class="{active:direction===k}" @click="direction=k">{{v}}</button></div>
      <form class="read" @submit.prevent="add">
        <input ref="field" v-model="entry" autocomplete="off" placeholder="扫描条码或输入商品编码，按回车添加" autofocus required/>
        <button class="primary"><Plus/>添加</button>
      </form>
      <form @submit.prevent="submit">
        <div class="scroll"><table>
          <thead><tr><th>商品</th><th>可用库存</th><th>本次数量</th><th>预计结存</th><th></th></tr></thead>
          <tbody><tr v-for="(r,i) in lines" :key="r.product_id">
            <td>{{product(r.product_id).name}}<small>{{r.code}}</small></td>
            <td>{{usable(r.product_id)}} {{product(r.product_id).unit}}<small>实存 {{stock(r.product_id)}} · 预留 {{balance(r.product_id)?.reserved??0}}</small></td>
            <td><input type="number" min="1" max="1000000000" required v-model="r.qty" aria-label="本次数量"/></td>
            <td :class="{error:direction==='out'&&r.qty>usable(r.product_id)}">{{stock(r.product_id)+(direction==='in'?1:-1)*r.qty}}</td>
            <td><button type="button" aria-label="移除" @click="lines.splice(i,1)"><Trash2/></button></td>
          </tr></tbody>
        </table></div>
        <p v-if="!lines.length">尚未添加商品。重复扫码会累加数量。</p>
        <p class="error" v-if="shortage">可用库存不足。扫码出库不能扣减销售预留，请调整数量或切换仓库。</p>
        <div class="read"><input v-model="reason" placeholder="填写业务原因或关联单号（可选）" maxlength="80"/>
          <button class="primary" :disabled="!lines.length||busy||shortage">确认{{direction==='in'?'入库':'出库'}}</button></div>
      </form>
      <p class="error" v-if="warning||error">{{warning||error}}</p>
      <p class="ok" v-if="message">{{message}}</p>
    </section>
    <section class="card">
      <h3><Barcode/>商品条码</h3>
      <label>选择商品<select v-model="selected"><option v-for="p in db.products" :value="p.id">{{p.name}} · {{p.sku}}</option></select></label>
      <label>条码值<input v-model.trim="custom" maxlength="64" placeholder="输入或扫描商品条码" @keydown.enter.prevent="bind"/></label>
      <div class="label-box"><svg ref="label" v-show="valid"/><p v-if="!valid">请输入 1–64 位不含空格的可打印 ASCII 字符</p></div>
      <div class="flex"><button class="primary" @click="bind" :disabled="!valid||busy">保存绑定</button>
        <button @click="printLabel" :disabled="!valid||![active?.barcode,active?.sku].includes(custom)"><Printer/>打印标签</button></div>
      <p>商品编码可直接扫码。每个商品可另绑一个条码，再次保存会替换原绑定。</p>
    </section>
  </div>
  <section class="card"><h3>本仓最近扫码流水</h3>
    <div class="scroll"><table><thead><tr><th>时间</th><th>商品</th><th>变动</th><th>结存</th><th>原因</th></tr></thead>
      <tbody><tr v-for="r in recent"><td>{{r.created_at}}</td><td>{{product(r.product_id).name}}</td><td>{{r.qty}}</td><td>{{r.balance}}</td><td>{{r.reason}}</td></tr></tbody>
    </table></div><p v-if="!recent.length">还没有扫码流水</p>
  </section>
  <Teleport to="body"><dialog ref="dialog" class="preview-sheet">
    <div class="print-actions"><b>商品标签</b><button @click="dialog.close()">关闭</button><button class="primary" @click="printPage">打印</button></div>
    <div class="label-box"><strong>{{active?.name}}</strong><svg ref="paper"/></div>
  </dialog></Teleport>
</template>
<style scoped>
.scan-grid{display:grid;grid-template-columns:minmax(0,1.8fr) minmax(300px,1fr);gap:18px;margin-bottom:18px}
.switch,.read{display:flex;gap:8px;margin:16px 0}
.switch{padding:4px;background:#f3f6fb;border-radius:9px}
.switch button{flex:1;justify-content:center;padding:10px}
.read .primary{display:flex;width:auto;margin:0;flex-shrink:0}
.read input{flex:1;min-width:0;max-width:none}
.scroll{overflow:auto}
td input{width:92px;max-width:none}
small{display:block;color:#74839a}
p{font-size:13px;line-height:1.7}
p:not(.error,.ok){color:#64748b}
.ok{color:#087f64}
.label-box{display:flex;flex-direction:column;align-items:center;gap:8px;padding:12px;margin:16px 0;border:1px dashed #cdd8e8;border-radius:10px}
.label-box svg{width:auto;height:auto;max-width:100%}
@media(max-width:1100px){.scan-grid{grid-template-columns:1fr}}
</style>
