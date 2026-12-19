<script setup>
import { ref } from "vue";
import { Download, FileSpreadsheet, Upload, CheckCircle2 } from "lucide-vue-next";
const props = defineProps({ run: Function, db: Object });
const reports = [
  ["inventory", "库存报表", "商品总库存、各仓结存和库存流水"],
  ["orders", "订单明细", "销售与采购明细、单价和已退数量"],
  ["finance", "财务对账", "应收应付、退货金额和待结算余额"],
];
const file = ref(null), result = ref(null), busy = ref(false), error = ref(""), success = ref("");
async function request(url, options = {}) {
  const res = await fetch("/api/excel/" + url, {
    ...options, headers: { Authorization: "Bearer " + sessionStorage.token },
  });
  if (!res.ok) throw Error((await res.json().catch(() => ({}))).detail || "操作失败，请检查文件及网络");
  return res;
}
async function perform(fn) {
  if (busy.value) return;
  busy.value = true;
  error.value = success.value = "";
  try { await fn(); } catch (e) { error.value = e.message; }
  finally { busy.value = false; }
}
function download(key, name) {
  perform(async () => {
    const blob = await (await request(key)).blob();
    const a = document.createElement("a");
    a.download = name + ".xlsx";
    a.href = URL.createObjectURL(blob);
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  });
}
function upload(preview) {
  perform(async () => {
    const body = file.value.files[0];
    if (!body || !/\.xlsx$/i.test(body.name) || body.size > 2097152) throw Error("请选择不超过 2 MB 的 .xlsx 文件");
    const response = await request("import?preview=" + preview, {method:"POST", body});
    const data = await response.json();
    if (preview) { result.value = data; return; }
    result.value = null;
    file.value.value = "";
    success.value = "已新增 " + data.count + " 种商品，期初库存已入账。";
    if (!await props.run()) success.value += "请刷新页面查看最新库存。";
  });
}
</script>
<template>
  <div class="title"><h1>Excel 导入导出</h1></div>
  <div class="excel">
    <section class="card">
      <h3><Upload />批量新增商品<i/><button @click="download('template','商品导入模板')"><Download />下载模板</button></h3>
      <p>在模板首张表填写商品信息，编码列建议设为文本。仓库必填，分类可留空，名称请参照模板中的仓库和分类表。</p>
      <p>每批最多 1,000 条，文件不超过 2 MB。已存在的编码不会覆盖，任一行有误时整批不写入。</p>
      <div class="upload">
        <input type="file" ref="file" aria-label="商品导入文件" accept=".xlsx" :disabled="busy" @change="result=null;success=error=''" />
        <button class="primary" :disabled="busy" @click="upload(true)">校验并预览</button>
      </div>
      <p v-if="error" class="error">{{ error }}</p>
      <p class="success" v-if="success"><CheckCircle2/> {{ success }}</p>
      <template v-if="result">
        <h3>已校验 {{ result.count }} 条 · 预览前 {{ result.sample.length }} 条<i/>
          <button class="primary" :disabled="busy" @click="upload(false)">确认导入 {{ result.count }} 条</button>
        </h3>
        <div class="sample"><table><thead><tr><th v-for="x in ['编码','名称','单位','分类','期初仓库','期初库存','安全库存']">{{x}}</th></tr></thead>
          <tbody><tr v-for="row in result.sample"><td v-for="v in row">{{v ?? '—'}}</td></tr></tbody>
        </table></div>
      </template>
    </section>
    <section class="card">
      <h3><FileSpreadsheet/>导出业务报表</h3>
      <div class="reports">
        <div v-for="[key,name,desc] in reports" :key="key">
          <strong>{{name}}</strong><p>{{desc}}</p>
          <button @click="download(key,name)" :disabled="busy"><Download/>导出 Excel</button>
        </div>
      </div>
    </section>
  </div>
</template>
<style scoped>
.excel {display:grid;gap:20px;min-width:0}
.excel section {min-width:0}
.excel p:not(.error,.success){color:#62728b;line-height:1.6}
.upload,.reports>div{background:#f5f8fd;border:1px solid #e2eaf5;border-radius:10px;padding:20px}
.upload,.success{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.upload{justify-content:space-between;margin-bottom:18px}
.upload input{max-width:100%;height:auto;background:transparent;border:0}
.success{color:#087d65}
.reports{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr));gap:16px}
.sample{overflow:auto}
</style>
