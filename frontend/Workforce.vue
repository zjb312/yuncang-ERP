<script setup>
import { computed, ref } from "vue";
import { Search, X } from "lucide-vue-next";

const props = defineProps({tab:String, db:Object, run:Function, busy:Boolean, error:String});
const attendance = props.tab === "attendance";
const month = ref(new Date(Date.now()+28800000).toISOString().slice(0,7));
const query = ref("");
const form = ref(null);
const money = x => "¥ " + (x/100).toLocaleString("zh-CN",{minimumFractionDigits:2,maximumFractionDigits:2});
const cents = n => Math.round(n*100);
const rows = computed(()=>{
  const byEmployee = list => new Map(list.filter(r => !r.month || r.month === month.value).map(r=>[r.employee_id,r]));
  const a = byEmployee(props.db.attendance), s = byEmployee(props.db.salaries), p = byEmployee(props.db.payroll);
  return props.db.employees.map(e=>({e,a:a.get(e.id),s:s.get(e.id),p:p.get(e.id)}));
});
const filtered = computed(()=>rows.value.filter(({e})=>
  [e.name,e.department,e.position,e.id].join(" ").includes(query.value.trim())));
const metrics = computed(()=>{
  const sum = fn => rows.value.reduce((n,r)=> n+(fn(r)||0),0);
  return attendance ? [
    ["已登记 / 在册",sum(r=>!!r.a)+" / "+rows.value.length],
    ["实际出勤",sum(r=>r.a?.worked)+" 天"],["请假合计",sum(r=>r.a?.leave)+" 天"],
    ["加班合计",sum(r=>r.a?.overtime)+" 小时"],
  ] : [
    ["已生成工资单",sum(r=>!!r.p)+" 份"],["本月工资合计",money(sum(r=>r.p?.total))],
    ["待发放（已确认）",money(sum(r=>r.p?.status==="已确认"?r.p.total:0))],
    ["已发放",money(sum(r=>r.p?.status==="已发放"?r.p.total:0))],
  ];
});
const configs = {
  attendance:["登记考勤",{scheduled:"应出勤（天）",worked:"实出勤（天）",leave:"请假（天）",overtime:"加班（小时）"}],
  salaries:["设置薪资",{base:"月基本工资（元）",rate:"加班单价（元 / 时）"}],
  payroll:["生成工资单",{bonus:"奖金（元）",deduction:"扣减（元）"}],
  detail:["工资明细",{}],
};
function open(row,type){
  const {a,s}=row;
  const values = type==="attendance" ? {scheduled:a?.scheduled??22,worked:a?.worked??22,leave:a?.leave??0,overtime:a?.overtime??0}
    : type==="salaries" ? {base:s?s.base/100:"",rate:s?s.rate/100:""} : {bonus:0,deduction:0};
  form.value={row,type,values};
}
const slip = computed(()=>{
  const {type,row:{a,s,p},values:v}=form.value;
  if(type==="detail") return p;
  if(type!=="payroll") return null;
  const earned=Math.round(s.base*a.worked/a.scheduled);
  return {...a,...s,earned,bonus:cents(v.bonus),deduction:cents(v.deduction),
    total:earned+a.overtime*s.rate+cents(v.bonus)-cents(v.deduction)};
});
async function save(){
  const {row,type,values}=form.value;
  const data={employee_id:row.e.id};
  if(type!=="salaries") data.month=month.value;
  for(const [k,v] of Object.entries(values)) data[k]=type==="attendance"?v:cents(v);
  if(await props.run(type,data)) form.value=null;
}
async function act(p,action,label){
  if(confirm(p.month+" · "+p.name+" · "+money(p.total)+"，确定"+label+"？"+(action==="pay"?"仅登记发放，不执行转账。":""))){
    if(await props.run("payactions",{id:p.id,action})) form.value=null;
  }
}
</script>
<template>
  <div class="title">
    <h1>{{ attendance?"考勤管理":"薪资管理" }}</h1><i/>
    <input type="month" aria-label="选择月份" v-model="month" required />
  </div>
  <div class="metrics">
    <section v-for="[label,value] in metrics" class="card" :key="label">
      <small>{{label}}</small><strong>{{value}}</strong>
    </section>
  </div>
  <section class="card">
    <h3 class="tools"><Search/><input placeholder="搜索姓名、部门、岗位" v-model="query"/><i/><small>共 {{filtered.length}} 人</small></h3>
    <p v-if="error && !form" class="error">{{error}}</p>
    <div class="scroll">
      <table>
        <thead><tr><th>员工</th><th>部门</th>
          <th v-for="h in attendance?['应出勤（天）','实出勤（天）','请假（天）','缺勤（天）','加班（时）']:['基本工资','加班单价','出勤天数','工资金额']">{{h}}</th>
          <th>状态</th><th>操作</th>
        </tr></thead>
        <tbody><tr v-for="r in filtered" :key="r.e.id">
          <td>{{r.e.name}} <small>#{{r.e.id}}</small></td><td>{{r.e.department}}</td>
          <template v-if="attendance">
            <td v-for="n in r.a?[r.a.scheduled,r.a.worked,r.a.leave,r.a.scheduled-r.a.worked-r.a.leave,r.a.overtime]:Array(5).fill(null)">{{n??'—'}}</td>
            <td><span class="tag">{{r.p?'已锁定':r.a?'已登记':'未登记'}}</span></td>
            <td><button :disabled="!!r.p||!month" @click="open(r,'attendance')">{{r.p?'已生成工资单':r.a?'修改考勤':'登记考勤'}}</button></td>
          </template>
          <template v-else>
            <td>{{r.s?money(r.s.base):'—'}}</td><td>{{r.s?money(r.s.rate):'—'}}</td>
            <td>{{r.a?.worked??'—'}}</td><td>{{r.p?money(r.p.total):'—'}}</td>
            <td><span class="tag">{{r.p?.status||(!r.s?'待设置':!r.a?'待考勤':'待生成')}}</span></td>
            <td><div class="flex"><button @click="open(r,'salaries')">设置薪资</button>
              <button v-if="r.p" @click="open(r,'detail')">工资明细</button>
              <button v-else :disabled="!r.a||!r.s" @click="open(r,'payroll')">生成工资单</button>
            </div></td>
          </template>
        </tr></tbody>
      </table>
    </div>
    <p v-if="!filtered.length">暂无匹配员工，请检查搜索条件或在人事管理中添加员工。</p>
    <p>{{attendance?'按月登记整数天数和小时数。缺勤 = 应出勤 − 实出勤 − 请假。生成工资单后锁定当月考勤。':'工资金额 = 基本工资 × 实出勤 ÷ 应出勤（四舍五入到分）+ 加班费 + 奖金 − 扣减。请假和缺勤不计薪，税费等需手动填入扣减。'}}</p>
    <small v-if="!attendance">列表显示当前薪资设置，历史金额以工资明细为准。发放仅登记状态，不执行转账。</small>
  </section>
  <div v-if="form" class="overlay">
    <form class="card workforce" @submit.prevent="form.type!=='detail' && save()">
      <h3>{{configs[form.type][0]}}<i/><button type="button" aria-label="关闭" @click="form=null"><X/></button></h3>
      <strong>{{form.row.p?.name||form.row.e.name}} · {{form.row.p?.department||form.row.e.department}} {{form.type==='salaries'?'':month}}</strong>
      <p v-if="form.type==='salaries'">设置对后续生成的工资单生效，已生成的金额保持不变。</p>
      <div class="fields">
        <label v-for="(label,k) in configs[form.type][1]" :key="k">{{label}}
          <input type="number" v-model="form.values[k]" required :min="k==='scheduled'?1:0" :step="form.type==='attendance'?1:0.01"/>
        </label>
      </div>
      <div class="summary" v-if="slip">
        <div>基本工资 {{money(slip.base)}} · 出勤 {{slip.worked}} / {{slip.scheduled}} 天</div>
        <span>出勤工资<i/>{{money(slip.earned)}}</span>
        <span>加班 {{slip.overtime}} 时 × {{money(slip.rate)}}<i/>{{money(slip.overtime*slip.rate)}}</span>
        <span>奖金<i/>{{money(slip.bonus)}}</span>
        <span>扣减<i/>− {{money(slip.deduction)}}</span>
        <span>工资金额<i/><strong>{{money(slip.total)}}</strong></span>
      </div>
      <p v-if="error" class="error">{{error}}</p>
      <template v-if="form.type==='detail'">
        <p>{{slip.status}} · 生成于 {{slip.created_at}}</p>
        <p v-if="slip.confirmed_at">确认于 {{slip.confirmed_at}}</p>
        <p v-if="slip.paid_at">发放登记于 {{slip.paid_at}}</p>
        <template v-if="slip.status==='待确认'">
          <button type="button" :disabled="busy" @click="act(slip,'withdraw','撤回工资单')">撤回重算</button>
          <button type="button" class="primary" :disabled="busy" @click="act(slip,'confirm','确认工资单，确认后不可修改')">确认工资单</button>
        </template>
        <button v-if="slip.status==='已确认'" type="button" class="primary" :disabled="busy" @click="act(slip,'pay','登记发放')">登记发放</button>
      </template>
      <button class="primary" v-else :disabled="busy||slip?.total<0">{{form.type==='payroll'?'生成工资单':'保存'}}</button>
    </form>
  </div>
</template>
<style scoped>
.metrics,.fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
.metrics{grid-template-columns:repeat(auto-fit,minmax(min(190px,100%),1fr));margin-bottom:18px}
.metrics strong{display:block;font-size:22px;margin-top:10px}
small{color:#71819a}
.scroll{overflow:auto}
button:disabled{cursor:not-allowed}
form.workforce{width:min(480px,94vw)}
.summary{background:#f4f7fc;border-radius:12px;padding:16px;margin:16px 0}
.summary span{margin-top:12px}
.summary strong{font-size:18px;color:#2563eb}
</style>
