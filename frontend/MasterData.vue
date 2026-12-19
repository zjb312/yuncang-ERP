<script setup>
import {computed, ref} from "vue";
import {Pencil, Search, X, RefreshCw} from "lucide-vue-next";
const props=defineProps({db:Object,run:Function,busy:Boolean,error:String});
const tabs={products:"商品",customers:"客户",suppliers:"供应商",warehouses:"仓库",categories:"商品分类"};
const key=ref("products"),query=ref(""),form=ref(null),saved=ref("");
const labels={name:"名称",min_stock:"安全库存",category_id:"商品分类",contact:"联系人",phone:"联系电话"};
const isGoods=computed(()=>key.value==="products");
const fields=computed(()=>isGoods.value?["name","category_id","min_stock"]:
  ["customers","suppliers"].includes(key.value)?["name","contact","phone"]:["name"]);
const category=id=>props.db.categories.find(c=>c.id===id)?.name||"未分类";
const rows=computed(()=>props.db[key.value].filter(r=>[r.sku,r.name,r.contact,r.phone,isGoods.value?category(r.category_id):""]
  .join(" ").toLowerCase().includes(query.value.trim().toLowerCase())));
function switchTab(k){
  key.value=k;query.value="";saved.value="";
}
function edit(row){
  saved.value="";
  const before=Object.fromEntries(fields.value.map(k=>[k,row[k]]));
  form.value={id:row.id,before,after:{...before}};
}
async function submit(){
  if(await props.run("records/"+key.value,form.value)){
    saved.value="已更新 "+form.value.after.name;
    form.value=null;
  }
}
</script>
<template>
  <div class="title"><h1>档案维护</h1><i/><button @click="run()" :disabled="busy"><RefreshCw/>刷新</button></div>
  <section class="card">
    <div class="tools">
      <button v-for="(name,k) in tabs" :class="{active:key===k}" @click="switchTab(k)">{{name}} · {{db[k].length}}</button>
      <i/><Search/><input v-model="query" placeholder="搜索名称、编码或联系方式"/>
    </div>
    <p v-if="saved" class="ok">{{saved}}</p>
    <p v-if="error&&!form" class="error">{{error}}</p>
    <div class="scroll"><table>
      <thead><tr><th>{{isGoods?"商品编码":"编号"}}</th><th v-for="k in fields">{{labels[k]}}</th>
        <template v-if="isGoods"><th>单位</th><th>当前总库存</th></template>
        <th>操作</th></tr></thead>
      <tbody><tr v-for="r in rows" :key="r.id">
        <td>{{r.sku||'#'+r.id}}</td>
        <td v-for="k in fields">{{k==="category_id"?category(r[k]):r[k]??"—"}}</td>
        <template v-if="isGoods"><td>{{r.unit}}</td><td :class="{low:r.stock<=r.min_stock}">{{r.stock}}</td></template>
        <td><button @click="edit(r)"><Pencil/>编辑</button></td>
      </tr></tbody>
    </table></div>
    <p v-if="!rows.length">暂无匹配的档案</p>
    <p class="hint">名称修改后，引用该档案的历史单据也会显示新名称。商品编码、计量单位和库存数量在此处不可修改。</p>
  </section>
  <div v-if="form" class="overlay">
    <form class="card" @submit.prevent="submit">
      <h3>编辑{{tabs[key]}}<i/><button type="button" aria-label="关闭" @click="form=null"><X/></button></h3>
      <label v-for="k in fields">{{labels[k]}}
        <select v-if="k==='category_id'" v-model="form.after[k]">
          <option :value="null">未分类</option><option v-for="c in db.categories" :value="c.id">{{c.name}}</option>
        </select>
        <input v-else-if="k==='min_stock'" type="number" min="0" max="1000000000" required v-model="form.after[k]"/>
        <input v-else :required="k==='name'" maxlength="120" v-model.trim="form.after[k]"/>
      </label>
      <p v-if="error" class="error">{{error}}</p>
      <button class="primary" :disabled="busy||fields.every(k=>form.before[k]===form.after[k])">保存修改</button>
    </form>
  </div>
</template>
<style scoped>
.tools{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:20px}
.tools button{padding:9px 12px}
.tools svg,.hint{color:#72819a}
.tools input{width:245px}
.scroll{overflow:auto}
.low{color:#c76208}
.ok{color:#07856e}
.hint{font-size:13px;line-height:1.6;margin-bottom:0}
</style>
