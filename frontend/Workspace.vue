<script setup>
import {computed,ref,onMounted,onUnmounted,nextTick,watch} from "vue";
import {Star, Store, Warehouse, Factory, BookOpen, Settings2, Users, Boxes, Search, ChevronRight, PanelLeft, X, RefreshCw, LogOut, Bell, CornerDownLeft, Menu, CheckCircle2, FileText} from "lucide-vue-next";

const props=defineProps({menus:Object,db:Object,tab:String,busy:Boolean,go:Function,run:Function});
const groups=[
  ["概览",["home","reports","approvals"],null],
  ["订单与财务",["sales","purchases","saleReturns","purchaseReturns","finance"],Store],
  ["仓储作业",["products","reservations","planning","scan","counts","transfers","movements"],Warehouse],
  ["生产管理",["production","boms"],Factory],
  ["基础资料",["customers","suppliers","warehouses","categories","records"],BookOpen],
  ["人事薪资",["employees","attendance","payroll"],Users],
  ["系统管理",["users","audit","excel"],Settings2],
];
const sections=computed(()=>groups.map(([name,keys,icon])=>({name,icon,keys:keys.filter(k=>props.menus[k])})).filter(x=>x.keys.length));
const currentGroup=computed(()=>sections.value.find(g=>g.keys.includes(props.tab)));
const expanded=ref(currentGroup.value?.icon ? currentGroup.value.name : "");
const storageKey="yc.pinned."+props.db.me.username;
const saved=localStorage.getItem(storageKey);
const pinned=ref((saved===null?["sales","products","planning"] : saved.split(",")).filter(k=>props.menus[k]));
function pin(k){
  pinned.value=pinned.value.includes(k)?pinned.value.filter(x=>x!==k):[...pinned.value,k];
  localStorage.setItem(storageKey,pinned.value.join(","));
}
function toggle(name){
  expanded.value=expanded.value===name&&!compact.value?"":name;
  compact.value=false;
}
function feedback(e){
  if(e.button!==0||matchMedia("(prefers-reduced-motion: reduce)").matches)return;
  const btn=e.target.closest("button:not(:disabled)");
  if(!btn)return;
  const bounds=btn.getBoundingClientRect();
  const spot=document.createElement("div");
  spot.className="press-spot";
  const size=Math.min(220,Math.max(bounds.width,bounds.height)*1.6);
  spot.style.cssText="width:"+size+"px;height:"+size+"px;left:"+(e.clientX-bounds.left-size/2)+"px;top:"+(e.clientY-bounds.top-size/2)+"px";
  btn.appendChild(spot);
  spot.addEventListener("animationend",()=>spot.remove(),{once:true});
  setTimeout(()=>spot.remove(),650);
}
const compact=ref(false),mobile=ref(false),palette=ref(false),query=ref(""),input=ref(),cursor=ref(0),toast=ref("");
const pending=computed(()=>[...props.db.sales,...props.db.purchases].filter(r=>r.approval==="待审批"&&r.status!=="已取消").length);
const role=computed(()=>props.db.roles.find(x=>x.id===props.db.me.role)?.name);
const matches=computed(()=>{
  const q=query.value.trim().toLowerCase();
  const pages=Object.entries(props.menus).map(([key,[title,icon]])=>({key,title,icon,subtitle:"功能"}));
  if(!q)return pages;
  const choices=pages.filter(x=>x.title.toLowerCase().includes(q));
  for(const key of ["products","sales","purchases","customers","suppliers"]){
    if(!props.menus[key])continue;
    for(const r of props.db[key]){
      if([r.sku,r.name,r.no,r.barcode].some(t=>t?.toLowerCase().includes(q))){
        choices.push({key,title:r.no||r.name,subtitle:r.sku||props.menus[key][0],icon:r.no?FileText:Boxes,filter:r.no||r.sku||r.name});
        if(choices.length>=40)return choices;
      }
    }
  }
  return choices;
});
function visit(key,filter=""){
  palette.value=mobile.value=false;
  expanded.value=sections.value.find(g=>g.keys.includes(key))?.name;
  props.go(key,filter);
}
async function openSearch(){
  query.value="";cursor.value=0;palette.value=true;
  await nextTick();input.value?.focus();
}
function move(n){
  cursor.value=Math.max(0,Math.min(matches.value.length-1,cursor.value+n));
  nextTick(()=>document.querySelector(".finder .current")?.scrollIntoView({block:"nearest"}));
}
function keydown(e){
  if(e.key==="Escape"){palette.value=mobile.value=false}
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"){
    e.preventDefault();
    if(!document.querySelector(".overlay,dialog[open]"))openSearch();
  }
}
let timer, heartbeat;
const connected=ref(true);
async function health(){
  if(document.hidden)return;
  try {
    const res=await fetch("/api/health",{cache:"no-store",signal:AbortSignal.timeout(5000)});
    connected.value=res.ok&&(await res.json()).ok===true;
  } catch {connected.value=false}
}
async function refresh(){
  if(await props.run()){
    toast.value="数据已更新";clearTimeout(timer);timer=setTimeout(()=>toast.value="",1800);
  }
}
watch(()=>props.tab,()=>{expanded.value=currentGroup.value?.name;mobile.value=false;window.scrollTo(0,0);nextTick(()=>document.querySelector(".nav-list .current-page")?.scrollIntoView({block:"nearest"}))});
onMounted(()=>{document.addEventListener("pointerdown",feedback);window.addEventListener("keydown",keydown);heartbeat=setInterval(health,30000)});
onUnmounted(()=>{document.removeEventListener("pointerdown",feedback);clearInterval(heartbeat);clearTimeout(timer);window.removeEventListener("keydown",keydown)});
</script>
<template>
<div class="workspace" :class="{compact}">
  <div class="veil" v-if="mobile" @click="mobile=false"></div>
  <aside class="rail" :class="{open:mobile}">
    <div class="wordmark">
      <img width="34" height="34" alt="" src="/brand.svg"/>
      <strong>云仓 <b>ERP</b></strong><i/><button class="mobile" aria-label="关闭导航" @click="mobile=false"><X/></button>
    </div>
    <nav class="nav-list" aria-label="功能导航">
      <section v-for="g in sections" :key="g.name">
        <button v-if="g.icon" class="parent" :class="{ingroup:currentGroup===g}" @click="toggle(g.name)" :aria-expanded="expanded===g.name" :title="g.name">
          <component :is="g.icon"/><span>{{g.name}}</span><ChevronRight class="caret"/>
        </button>
        <div :data-group="g.name" class="children" :class="{open:!g.icon||expanded===g.name,sub:!!g.icon}" :inert="g.icon&&expanded!==g.name?true:undefined">
          <div><div v-for="k in g.keys" :key="k" class="nav-item">
            <button :data-page="k" @click="visit(k)" :class="{'current-page':tab===k}" :title="menus[k][0]" :aria-label="menus[k][0]" :aria-current="tab===k?'page':undefined">
              <component v-if="!g.icon" :is="menus[k][1]"/><span>{{menus[k][0]}}</span>
              <b v-if="k==='approvals'&&pending">{{pending}}</b>
            </button>
            <button v-if="g.icon" class="pin" :class="{marked:pinned.includes(k)}" :aria-pressed="pinned.includes(k)" :title="pinned.includes(k)?'从常用移除':'添加到常用'" @click="pin(k)"><Star/></button>
          </div></div>
        </div>
      </section>
      <section v-if="pinned.length" class="pinned">
        <div class="group-label">常用功能</div>
        <button v-for="k in pinned" :key="k" :title="menus[k][0]" :aria-label="'常用 · '+menus[k][0]" @click="visit(k)">
          <component :is="menus[k][1]"/><span>{{menus[k][0]}}</span>
        </button>
      </section>
    </nav>
    <div class="identity"><b>{{db.me.username[0].toUpperCase()}}</b><div><strong>{{db.me.username}}</strong><small>{{role}}</small></div><i/>
      <button @click="run('logout',{})" title="退出登录" aria-label="退出登录"><LogOut/></button>
    </div>
  </aside>
  <main class="desk">
    <header class="topline">
      <button class="collapse" title="切换导航宽度" @click="compact=!compact"><PanelLeft/></button>
      <button class="mobile" aria-label="打开导航" @click="mobile=true"><Menu/></button>
      <div class="crumb">{{sections.find(s=>s.keys.includes(tab))?.name}} <ChevronRight/></div>
      <strong>{{menus[tab]?.[0]}}</strong><i/>
      <button class="launch" @click="openSearch"><Search/><span>搜索功能、商品和订单</span><kbd>Ctrl K</kbd></button>
      <button title="刷新" aria-label="刷新" @click="refresh" :disabled="busy"><RefreshCw :class="{spinning:busy}"/></button>
      <button v-if="menus.approvals" class="inbox" :title="'待审批 '+pending+' 单'" @click="visit('approvals')"><Bell/><em v-if="pending"/></button>
      <div class="online" :class="{offline:!connected}"><em/>{{connected?'已连接':'连接中断'}}</div>
    </header>
    <article :key="tab" class="view"><slot/></article>
  </main>
  <div v-if="palette" class="overlay search-layer" @click.self="palette=false">
    <section class="card finder" role="dialog" aria-label="快速查找">
      <div class="flex"><Search/><input ref="input" v-model="query" @input="cursor=0" @keydown.down.prevent="move(1)" @keydown.up.prevent="move(-1)" @keydown.enter.prevent="matches[cursor]&&visit(matches[cursor].key,matches[cursor].filter)" placeholder="输入功能、商品、客户或订单号"/><button @click="palette=false">Esc</button></div>
      <div class="found"><button v-for="(v,index) in matches" :class="{current:index===cursor}" @click="visit(v.key,v.filter)"><component :is="v.icon"/>{{v.title}}<i/><small>{{v.subtitle}}</small><CornerDownLeft/></button>
      <p v-if="!matches.length">没有匹配的功能或记录</p></div>
    </section>
  </div>
  <div v-if="toast" class="toast"><CheckCircle2/>{{toast}}</div>
</div>
</template>
