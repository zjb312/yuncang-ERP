<script setup>
import { computed, ref } from "vue";
import { Plus, Search, X, ShieldCheck } from "lucide-vue-next";

const props = defineProps({ tab:String, db:Object, run:Function, busy:Boolean, error:String });
const users = props.tab === "users", audit = props.tab === "audit";
const title = users ? "账号权限" : audit ? "操作审计" : "审批中心";
const query = ref(""), filter = ref("待审批"), form = ref(null);
const scopes = {
  admin:"所有模块、账号与审批设置", manager:"业务管理、财务、审批及审计",
  operator:"采购销售、生产、仓储及往来单位", finance:"财务管理、经营分析",
  hr:"人事、考勤及薪资",
};
const role = id => props.db.roles.find(x=>x.id===id)?.name || id;
const name = (key,id) => props.db[key].find(x=>x.id===id)?.name || "—";
const all = computed(()=>{
  if (users) return props.db.users.map(r=>({...r, label:role(r.role)}));
  if (audit) return props.db.audits;
  return ["sales","purchases"].flatMap(kind=>props.db[kind].map(r=>({
    ...r, kind, type:kind==="sales"?"销售":"采购",
    partner:name(kind==="sales"?"customers":"suppliers",r.partner_id),
    amount:(r.items.reduce((n,i)=>n+Math.round(i.price*100)*i.qty,0)/100).toFixed(2),
    decision:r.status==="已取消"?"已取消":r.approval,
  }))).sort((a,b)=>b.created_at.localeCompare(a.created_at));
});
const rows = computed(()=>all.value.filter(r=>
  (users||audit||!filter.value||r.decision===filter.value) &&
  Object.values(r).join(" ").toLowerCase().includes(query.value.trim().toLowerCase())));
const columns = users ? ["账号","角色","访问范围","状态","操作"] :
  audit ? ["时间","账号","操作","详情"] :
  ["订单","类型","往来单位","金额（元）","提交人","审批状态","审批人","操作"];

function edit(row) {
  form.value = { id:row?.id, username:row?.username||"", role:row?.role||"operator",
    enabled:row?!!row.enabled:true, password:"" };
}
async function save(action) {
  const f = form.value;
  let url, data;
  if (users) {
    url = f.id ? "users/"+f.id+"/update" : "users";
    data = f.id ? {role:f.role, enabled:f.enabled} : {username:f.username,role:f.role};
    if (f.password) data.password=f.password;
  } else {
    url = f.row.kind+"/"+f.row.id+"/"+action;
    data = {note:f.note};
  }
  if (await props.run(url,data)) form.value=null;
}
function toggle(){
  if(confirm("确定"+(props.db.approval_enabled?"关闭":"开启")+"新订单审批？已创建订单不受影响。"))
    props.run("settings",{approval_enabled:!props.db.approval_enabled});
}
</script>

<template>
  <div class="title">
    <h1>{{title}}</h1><i/>
    <button v-if="users" class="primary" @click="edit()"><Plus/>新增账号</button>
    <button v-if="tab==='approvals' && db.me.role==='admin'" :disabled="busy" @click="toggle"><ShieldCheck/>{{db.approval_enabled?'关闭':'开启'}}新订单审批</button>
  </div>
  <p class="error" v-if="error && !form">{{error}}</p>
  <section class="card">
    <div class="flex tools">
      <template v-if="tab==='approvals'">
        <button v-for="s in ['待审批','已批准','已驳回','']" :key="s" :class="{active:filter===s}" @click="filter=s">{{s||'全部'}}</button>
      </template>
      <div class="flex"><Search/><input v-model="query" placeholder="搜索当前列表" /></div>
      <i/>共 {{rows.length}} 条
    </div>
    <div class="scroll">
      <table>
        <thead><tr><th v-for="c in columns">{{c}}</th></tr></thead>
        <tbody>
          <tr v-for="r in rows" :key="r.no||r.id">
            <template v-if="users">
              <td>{{r.username}}</td><td>{{r.label}}</td><td>{{scopes[r.role]}}</td>
              <td><span :class="{tag:true,warn:!r.enabled}">{{r.enabled?'正常':'已停用'}}</span></td>
              <td><button v-if="r.role!=='admin'" @click="edit(r)">编辑</button><template v-else>内置账号</template></td>
            </template>
            <template v-else-if="audit">
              <td>{{r.created_at}}</td><td>{{r.username}}</td><td>{{r.action}}</td><td class="detail">{{r.detail}}</td>
            </template>
            <template v-else>
              <td>{{r.no}}<small>{{r.created_at}}</small></td><td>{{r.type}}</td><td>{{r.partner}}</td>
              <td>{{r.amount}}</td><td>{{r.creator || '—'}}</td>
              <td><span class="tag" :class="{warn:r.decision==='已驳回'}">{{r.decision}}</span></td>
              <td>{{r.reviewer || '—'}}</td>
              <td><button @click="form={row:r,note:''}">{{r.decision==='待审批'?'审核':'详情'}}</button></td>
            </template>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="!rows.length">暂无符合条件的记录</p>
  </section>
  <div v-if="form" class="overlay">
    <form class="card" @submit.prevent="users && save()">
      <h3>{{users?(form.id?'编辑账号':'新增账号'):form.row.no}}<i/><button type="button" aria-label="关闭" @click="form=null"><X/></button></h3>
      <template v-if="users">
        <label>账号<input v-model.trim="form.username" minlength="2" maxlength="40" required :disabled="!!form.id" autocomplete="off"/></label>
        <label>角色<select v-model="form.role" required><option v-for="r in db.roles.filter(x=>x.id!=='admin')" :value="r.id">{{r.name}}</option></select></label>
        <small>{{ scopes[form.role] }}</small>
        <label>{{form.id?'重置密码（留空则不变）':'初始密码'}}<input v-model="form.password" type="password" autocomplete="new-password" placeholder="8 至 128 个字符" minlength="8" maxlength="128" :required="!form.id"/></label>
        <label v-if="form.id">账号状态<select v-model="form.enabled"><option :value="true">正常</option><option :value="false">停用</option></select></label>
        <button class="primary" :disabled="busy">保存</button>
      </template>
      <template v-else>
        <p>{{form.row.partner}} · {{name('warehouses',form.row.warehouse_id)}}</p>
        <div v-for="i in form.row.items" class="flex line">{{name('products',i.product_id)}}<i/>{{i.qty}} × ¥ {{i.price.toFixed(2)}}</div>
        <p>合计 ¥ {{form.row.amount}}</p>
        <template v-if="form.row.decision==='待审批'">
          <p v-if="db.me.role!=='admin' && db.me.username===form.row.creator">请由其他审批人审核本人提交的订单。</p>
          <template v-else>
            <label>审批意见<input v-model.trim="form.note" maxlength="120" placeholder="可选"/></label>
            <div class="flex"><button type="button" :disabled="busy" @click="save('reject')">驳回订单</button>
              <button type="button" class="primary" :disabled="busy" @click="save('approve')">批准订单</button></div>
          </template>
        </template>
        <p v-else class="detail">{{form.row.decision}} · {{form.row.review_note||'无审批意见'}}</p>
      </template>
      <p v-if="error" class="error">{{error}}</p>
    </form>
  </div>
</template>

<style scoped>
.tools {margin-bottom:18px;flex-wrap:wrap;color:#687890}
.tools input{width:180px}
small {display:block;color:#718099;margin-top:5px}
.detail{white-space:normal;overflow-wrap:anywhere;max-width:420px}
.line{padding:12px 0;border-bottom:1px solid #edf1f7}
.flex button.primary {width:auto;margin:0}
</style>
