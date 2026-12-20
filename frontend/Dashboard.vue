<script setup>
import { computed, ref, watch } from "vue";
import {
  ArrowUpRight, ArrowRight, ShoppingBag, PackageOpen, Factory, TriangleAlert,
  CalendarDays, ScanBarcode, Boxes, ArrowLeftRight, ClipboardList, ChevronRight,
} from "lucide-vue-next";

const props = defineProps({db:Object,go:Function});
const range=ref(7), focus=ref(null);
const day=ago=>new Date(Date.now()+28800000-ago*86400000).toISOString().slice(0,10);
const low=computed(()=>props.db.products.filter(p=>p.stock<=p.min_stock).sort((a,b)=>a.stock/Math.max(1,a.min_stock)-b.stock/Math.max(1,b.min_stock)));
const pending=(orders,states)=>orders.filter(r=>r.approval==="已批准"&&states.includes(r.status)).length;
const cards=computed(()=>[
  ["待发货订单",pending(props.db.sales,["待发货","部分发货"]),"sales",ShoppingBag,"#2658d5","单","已审批 · 含部分发货"],
  ["待入库采购",pending(props.db.purchases,["待入库","部分入库"]),"purchases",PackageOpen,"#029c88","单","已审批 · 含部分入库"],
  ["生产中工单",props.db.production.filter(r=>r.status==="生产中").length,"production",Factory,"#287ce4","单","已领料 · 待完工"],
  ["低库存商品",low.value.length,"products",TriangleAlert,"#eb8123","种","达到或低于安全库存"],
]);
const points=computed(()=>{
  const dates=Array.from({length:range.value},(_,i)=>({date:day(range.value-i-1),qty:[0,0]}));
  const index=new Map(dates.map(r=>[r.date,r]));
  for(const m of props.db.movements){
    const row=index.get(m.created_at.slice(0,10));
    if(row&&m.qty)row.qty[m.qty>0?0:1]++;
  }
  return dates;
});
const top=computed(()=>Math.ceil(Math.max(4,...points.value.flatMap(r=>r.qty))/4)*4);
const x=i=>600*i/(range.value-1);
const y=v=>160*(1-v/top.value);
const lines=computed(()=>["#2658d5","#009b85"].map((color,k)=>{
  let path="M 0 "+y(points.value[0].qty[k]);
  for(let i=1;i<range.value;i++){
    const mid=(x(i-1)+x(i))/2;
    path+=" C "+mid+" "+y(points.value[i-1].qty[k])+" "+mid+" "+y(points.value[i].qty[k])+" "+x(i)+" "+y(points.value[i].qty[k]);
  }
  return {color,path,name:k?"出库":"入库",count:points.value.reduce((a,p)=>a+p.qty[k],0)};
}));
function locate(e){
  const rect=e.currentTarget.getBoundingClientRect();
  focus.value=Math.max(0,Math.min(range.value-1,Math.round((e.clientX-rect.left)/rect.width*(range.value-1))));
}
watch(range,()=>focus.value=null);
const level=computed(()=>props.db.products.length?Math.round((1-low.value.length/props.db.products.length)*100):0);
const pivot=ref(0);
function point(event) {
  const box=event.currentTarget.getBoundingClientRect();
  pivot.value=(event.clientX-box.left)/box.width-.5;
}
const shortcuts=[
  ["扫码出入库","scan",ScanBarcode,"#2658d5"],
  ["仓库调拨","transfers",ArrowLeftRight,"#009f8b"],
  ["补货计划","planning",Boxes,"#297de5"],
  ["预留与拣货","reservations",ClipboardList,"#de7c22"],
];
const customers=computed(()=>new Map(props.db.customers.map(r=>[r.id,r.name])));
const orderTotal=r=>(r.items.reduce((s,i)=>s+Math.round(i.price*100)*i.qty,0)/100).toLocaleString("zh-CN",{minimumFractionDigits:2,maximumFractionDigits:2});
const status=r=>r.status==="已取消"||r.approval==="已批准"?r.status:r.approval;
</script>
<template>
  <div class="dash">
    <div class="lead"><h1>运营概览</h1><div><CalendarDays/>{{day(0).replaceAll("-"," / ")}}</div></div>
    <div class="metrics" @pointermove="point" @pointerleave="pivot=0">
      <div class="numbers">
        <button v-for="[label,n,key,icon,color,unit,sub] in cards" :key="key" class="metric" @click="go(key)">
          <div class="caption">{{label}} <ArrowUpRight/></div>
          <div class="value"><b>{{n}}</b> {{unit}}</div>
          <small>{{sub}}</small>
        </button>
      </div>
      <svg viewBox="0 -20 280 176" class="blueprint" aria-hidden="true">
        <defs>
          <pattern id="floor" width="52" height="26" patternUnits="userSpaceOnUse">
            <path d="M0 13 26 0 52 13 26 26Z" fill="none" stroke="#84b9ff" stroke-opacity=".21" stroke-width=".7"/>
          </pattern>
          <g id="crate" stroke="#94c8ff" stroke-width=".85" stroke-linejoin="round">
            <path d="M0 0 26 -13 52 0 26 13Z" fill="#457ab8"/>
            <path d="M0 0V29L26 42V13Z" fill="#214880"/>
            <path d="M26 13V42L52 29V0Z" fill="#183866"/>
            <path d="M10 -5 36 8V18L42 15V5L16 -8Z" fill="#92bcf7" stroke="none"/>
            <path d="M5 19l7 3.5v5L5 24Z" fill="#76a1db" stroke="none"/>
          </g>
        </defs>
        <rect width="280" height="150" fill="url(#floor)" opacity=".8"/>
        <g :style="{transform:'translateX('+pivot*10+'px)'}">
          <path d="M-8 83 52 53 88 71 166 32 265 82 140 145 62 106 0 137" stroke="#80e4d4" stroke-width="1.4" stroke-dasharray="5 5" fill="none" class="route"/>
          <use href="#crate" x="122" y="34"/><use href="#crate" x="90" y="50"/>
          <use href="#crate" x="154" y="50"/><use href="#crate" x="122" y="66"/>
          <use href="#crate" x="122" y="3"/><use href="#crate" x="154" y="19"/>
          <use href="#crate" x="122" y="35"/><use href="#crate" x="90" y="82"/>
          <use href="#crate" x="190" y="75"/>
          <circle cx="62" cy="106" r="3.2" fill="#77f5d9"/><circle cx="265" cy="82" r="3.2" fill="#77f5d9"/>
        </g>
      </svg>
    </div>
    <div class="split">
      <section class="panel">
        <div class="head"><h3>出入库趋势</h3>
          <div class="period" :class="{long:range===30}"><button v-for="n in [7,30]" :class="{picked:range===n}" @click="range=n" :aria-pressed="range===n">近 {{n}} 天</button></div>
        </div>
        <div class="legend">
          <div v-for="s in lines"><em :style="{background:s.color}"/>{{s.name}} <b>{{s.count}}</b> 笔</div>
          <button @click="go('movements')">库存流水 <ArrowRight/></button>
        </div>
        <div class="graph" @pointermove="locate" @pointerdown="locate" @pointerleave="focus=null" tabindex="0" role="group" aria-label="每日出入库笔数，左右键切换日期"
          @keydown.left.prevent="focus=Math.max(0,(focus??range)-1)" @keydown.right.prevent="focus=Math.min(range-1,(focus??-1)+1)" @blur="focus=null">
          <div class="gridline" v-for="i in [0,1,2,3,4]" :style="{top:i*25+'%'}"><small>{{top*(4-i)/4}}</small></div>
          <svg :key="range" class="trace" viewBox="0 0 600 160" preserveAspectRatio="none" aria-hidden="true">
            <defs><linearGradient v-for="(s,k) in lines" :id="'dashArea'+k" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" :stop-color="s.color" stop-opacity=".23"/><stop offset="100%" :stop-color="s.color" stop-opacity=".01"/>
            </linearGradient></defs>
            <g v-for="(s,k) in lines">
              <path :d="s.path+' L600 160 L0 160 Z'" :fill="'url(#dashArea'+k+')'"/>
              <path :d="s.path" fill="none" :stroke="s.color" stroke-width="2.6" vector-effect="non-scaling-stroke" pathLength="1" class="sweep"/>
            </g>
          </svg>
          <template v-for="(r,i) in points">
            <small v-if="range===7||i%6===0||i===range-1" class="date" :style="{left:x(i)/6+'%'}">{{r.date.slice(5).replace('-','/')}}</small>
            <template v-if="range===7||focus===i||i===range-1"><em v-for="(s,k) in lines" class="dot" :style="{left:x(i)/6+'%',top:y(r.qty[k])/1.6+'%',background:s.color}"/></template>
          </template>
          <div v-if="points[focus]" class="guide" :style="{left:x(focus)/6+'%'}">
            <div class="tip" :class="{flip:focus>=range/2}" aria-live="polite">{{points[focus].date}}
              <div v-for="(s,k) in lines"><em :style="{background:s.color}"/>{{s.name}} {{points[focus].qty[k]}} 笔</div>
            </div>
          </div>
        </div>
      </section>
      <section class="panel inventory">
        <div class="head"><h3>库存健康度</h3><button @click="go('products')">商品库存 <ArrowRight/></button></div>
        <div class="level"><strong>{{level}}%</strong> <small>高于安全库存 · {{db.products.length-low.length}} / {{db.products.length}} 种</small></div>
        <div class="stock-bar"><div :style="{width:level+'%'}"></div></div>
        <div class="head"><b>需关注的商品</b><button @click="go('planning')">补货计划 <ChevronRight/></button></div>
        <button class="risk" v-for="p in low.slice(0,3)" @click="go('products',p.sku)">
          <div>{{p.name}}<small>{{p.sku}}</small></div><i/><strong>剩 {{p.stock}} {{p.unit}}</strong><ChevronRight/>
        </button>
        <p v-if="!low.length">所有商品均高于安全库存</p>
      </section>
      <section class="panel orders">
        <div class="head"><h3>最近销售订单</h3><button @click="go('sales')">全部订单 <ArrowRight/></button></div>
        <div class="scroller"><table>
          <thead><tr><th>订单编号</th><th>客户</th><th>金额（元）</th><th>状态</th></tr></thead>
          <tbody><tr v-for="r in db.sales.slice(0,5)" :key="r.id">
            <td><button class="orderno" @click="go('sales',r.no)">{{r.no}}</button></td><td>{{customers.get(r.partner_id)}}</td><td>{{orderTotal(r)}}</td>
            <td><span :class="{done:status(r)==='已发货',wait:status(r)==='待审批',off:['已取消','已驳回'].includes(status(r))}"><em/>{{status(r)}}</span></td>
          </tr></tbody>
        </table></div>
        <small v-if="!db.sales.length">尚无销售订单</small>
      </section>
      <section class="panel">
        <div class="head"><h3>快捷操作</h3></div>
        <div class="quick">
          <button v-for="[name,key,icon] in shortcuts" @click="go(key)">
            <component :is="icon"/>{{name}}<ArrowUpRight class="arrow"/>
          </button>
        </div>
      </section>
    </div>
  </div>
</template>
<style scoped>
 .dash{--ink:#182841;--muted:#687990;--gap:18px;color:var(--ink)}
.lead,.lead>div,.head,.legend,.legend div,.period,.tip div,.caption,.level{display:flex;align-items:center}
.lead,.head{justify-content:space-between;gap:8px}
.lead{margin:0 0 18px}
.lead h1{font-size:24px;letter-spacing:-.4px}
.lead>div{color:var(--muted);gap:8px;font-size:13px}
.lead svg{width:16px}
.metrics{display:flex;position:relative;isolation:isolate;overflow:hidden;background:#132f55;color:white;border-radius:12px;margin-bottom:var(--gap)}
.numbers{width:79%;display:grid;grid-template-columns:repeat(4,minmax(0,1fr))}
.blueprint{position:absolute;right:0;top:0;height:100%;width:24%;pointer-events:none;z-index:-1;mask-image:linear-gradient(90deg,transparent,#000 32%)}
.blueprint g{transition:transform .55s ease-out}
.route{animation:route 9s linear infinite}
@keyframes route{to{stroke-dashoffset:-120}}
.metric{display:block;text-align:left;position:relative;padding:22px clamp(16px,2.2vw,38px);color:#d1def2;border-radius:0;transition:background .2s}
.metric+.metric:before{content:"";position:absolute;left:0;top:22%;bottom:22%;border-left:1px solid #ffffff28}
.metric:hover,.metric:focus-visible{background:#ffffff0d}
.metric:after{content:"";position:absolute;bottom:0;left:10%;width:80%;height:3px;background:#77ebcf;transform:scaleX(0);transition:transform .26s var(--motion)}
.metric:hover:after,.metric:focus-visible:after{transform:scaleX(1)}
.caption{gap:7px;white-space:nowrap;font-weight:500}
.caption svg{width:14px;color:#9db8de;transition:transform .25s}
.metric:hover svg{transform:translate(3px,-3px);color:#fff}
.metric small{font-size:12px;color:#a9bfdc;white-space:nowrap}
.value{margin:7px 0;color:#a9bfdc;font-size:12px}
.value b{display:inline-block;font:600 34px/1.15 "Segoe UI",Arial;color:white;margin-right:4px;animation:rise .35s var(--motion)}
.split{display:grid;gap:var(--gap);grid-template-columns:minmax(0,1.95fr) minmax(318px,1fr)}
.panel{min-width:0;border:1px solid #e2e7ef;border-radius:11px;background:white;padding:19px 22px;animation:rise .35s var(--motion) both}
.panel:nth-child(n+3){animation-delay:80ms}
.head{min-height:30px}
.head h3{font-size:16px;margin:0}
.head button,.legend button{font-size:12px;gap:5px;color:var(--brand);padding:5px}
.head button svg,.legend button svg{width:14px;height:14px}
.period{padding:3px;background:#f1f4fa;border-radius:9px}
.period button{padding:5px 10px;color:var(--muted);border-radius:6px}
.period{position:relative;isolation:isolate;border-radius:7px}
.period:before{content:"";position:absolute;inset:3px auto 3px 3px;width:calc(50% - 3px);border-radius:5px;background:white;box-shadow:0 1px 4px #1029541a;z-index:-1;transition:transform .22s var(--motion)}
.period.long:before{transform:translateX(100%)}
.period button{width:68px;justify-content:center;font-size:12px}
.period .picked{color:var(--brand);font-weight:600}
.legend{margin-top:11px;gap:20px}
.legend div,.key>div{gap:7px;font-size:12px;color:var(--muted)}
.legend b,.key b{color:var(--ink);font-size:14px}
.legend button,.key b,.warning strong{margin-left:auto}
.dash em{width:8px;height:8px;display:block;border-radius:50%;flex:none}
.graph{height:163px;position:relative;margin:25px 16px 26px 34px;cursor:crosshair}
.gridline{position:absolute;left:0;right:0;border-top:1px dashed #e4eaf4}
.graph small{position:absolute;color:#8090a8;font:11px Arial;white-space:nowrap}
.gridline small{right:calc(100% + 10px);transform:translateY(-50%)}
.date{top:calc(100% + 12px);transform:translateX(-50%)}
.trace{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
.sweep{stroke-dasharray:1.1 1.1;animation:draw .9s ease both}
.dash .dot{position:absolute;transform:translate(-50%,-50%);border:2px solid white;width:9px;height:9px;box-shadow:0 1px 5px #3040832b}
.guide{transition:left .1s ease-out;position:absolute;inset:0 auto 0 0;border-left:1px dashed #858aad;pointer-events:none}
.tip{position:absolute;left:9px;top:5px;padding:12px 15px;background:#152241f5;color:white;border-radius:11px;font-size:12px;white-space:nowrap;box-shadow:0 8px 20px #17254018}
.tip div{margin-top:8px;gap:8px}
.tip.flip{left:auto;right:9px}
 .level{margin:16px 0 10px;justify-content:space-between;color:var(--muted)}
.level strong{font-size:30px;letter-spacing:-1px;color:var(--ink)}
.stock-bar{height:8px;background:#edaf66;margin-bottom:22px;overflow:hidden;border-radius:3px}
.stock-bar div{background:#129b88;height:100%;transform-origin:left;animation:grow .65s both}
@keyframes grow{from{transform:scaleX(0)}}
.risk,.quick button{width:100%;padding:12px 4px;color:var(--ink);text-align:left;border-top:1px solid #edf0f4;border-radius:0;font-size:13px;transition:padding .22s,background .22s}
.risk:hover,.quick button:hover{padding-left:10px;background:#f6f9fd}
.risk small{display:block;margin-top:3px;font-size:11px;color:var(--muted)}
.risk strong{font-weight:500;color:#bd5913}
.risk svg,.quick .arrow{width:15px;color:#8697ad;transition:transform .22s}
.risk:hover svg,.quick button:hover .arrow{transform:translateX(3px);color:var(--brand)}
.orderno{font-size:12px;padding:0}
.orderno:hover{text-decoration:underline;background:none}
.scroller{overflow:auto;margin-top:11px}
.orders table{border-spacing:0;font-size:13px}
.orders th,.orders td{padding:10px 12px;border-bottom:1px solid #eef1f7}
.orders th{background:#f6f8fc;font-weight:500;color:var(--muted);font-size:12px}
.orders tr:last-child td{border:0}
.orders span{display:inline-flex;gap:5px;padding:3px 8px;font-size:12px;border-radius:7px;background:#edf3ff;color:#3767dc}
.orders span em{width:5px;height:5px;background:currentColor}
.orders .done{background:#e5f8f3;color:#07836d}
.orders .wait{background:#fff3e0;color:#b76604}
.orders .off{background:#f2f4f7;color:var(--muted)}
 .quick{margin-top:10px}
.quick button{padding:18px 5px;gap:13px;font-size:14px}
.quick button svg:first-child{color:#436294}
.quick .arrow{margin-left:auto}
@keyframes rise{from{opacity:0;translate:0 6px}to{opacity:1;translate:0 0}}
@keyframes draw{from{stroke-dashoffset:1.1}to{stroke-dashoffset:0}}
@media(max-width:1250px){.numbers{width:100%}.blueprint{display:none}}
@media(max-width:1120px){.split{grid-template-columns:1fr}.metric{padding:18px 12px}}
@media(max-width:880px){.numbers{grid-template-columns:repeat(2,1fr)}.metric{padding:14px 19px}.metric:nth-child(3):before{display:none}.metric small{font-size:11px}.value b{font-size:28px}}
@media(max-width:800px){.dash{--gap:12px}.panel{padding:14px}.legend{gap:8px}.legend div{gap:3px}.date{font-size:9px!important}}
@media(prefers-reduced-motion:reduce){.dash *{animation:none!important;transition:none!important}}
</style>
