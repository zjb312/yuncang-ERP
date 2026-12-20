<script setup>
import { ref, computed } from "vue";
import { Plus, X, Search } from "lucide-vue-next";
import { printDocument } from "./print.js";

const props = defineProps({
  db: Object,
  tab: String,
  title: String,
  run: Function,
  error: String,
  busy: Boolean,
});
const finance = props.tab === "finance";
const count = props.tab === "counts";
const kind = props.tab === "saleReturns" ? "sales" : "purchases";
const section = ref("sales");
const query = ref("");
const form = ref(null);
const history = computed(() => section.value === "payments");
const table = computed(() =>
  finance ? section.value : count ? "counts" : "returns",
);
const find = (key, id) => props.db[key].find((x) => x.id === id);
const name = (key, id) => find(key, id)?.name;
const partner = (type, order) =>
  name(type === "sales" ? "customers" : "suppliers", order.partner_id);
const money = (cents) =>
  (cents / 100).toLocaleString("zh-CN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
const payLabel = (type, value) =>
  type === "sales"
    ? value > 0
      ? "收款"
      : "退给客户"
    : value > 0
      ? "付款"
      : "收到退款";
const orders = (type) => props.db[type].filter((o) => ["已发货", "已入库", "部分发货", "部分入库"].includes(o.status));
const totals = computed(() =>
  ["sales", "purchases"].flatMap((type) =>
    [1, -1].map((sign) =>
      orders(type).reduce((sum, o) => sum + Math.max(0, sign * o.due_cents), 0),
    ),
  ),
);
const headers = computed(() =>
  count
    ? ["盘点单号", "仓库", "商品", "账面", "实盘", "差异", "备注", "时间"]
    : !finance
      ? [
          "退货单号",
          "原单",
          "仓库",
          "商品",
          "退货数量",
          "金额（元）",
          "备注",
          "时间",
        ]
      : history.value
        ? ["流水号", "原单", "往来单位", "类型", "金额（元）", "备注", "时间"]
        : [
            "单号",
            "往来单位",
            "履约金额（元）",
            "退货金额",
            "已结净额",
            "未结净额",
            "状态",
          ],
);
function cells(r) {
  if (count)
    return [
      r.no,
      name("warehouses", r.warehouse_id),
      name("products", r.product_id),
      r.expected,
      r.actual,
      r.actual - r.expected,
      r.reason,
      r.created_at,
    ];
  if (!finance)
    return [
      r.no,
      find(kind, r.order_id).no,
      name("warehouses", r.warehouse_id),
      name("products", r.product_id),
      r.qty,
      money(r.cents),
      r.reason,
      r.created_at,
    ];
  if (history.value) {
    const o = find(r.kind, r.order_id);
    return [
      r.no,
      o.no,
      partner(r.kind, o),
      payLabel(r.kind, r.cents),
      money(Math.abs(r.cents)),
      r.reason,
      r.created_at,
    ];
  }
  return [
    r.no,
    partner(section.value, r),
    money(r.total_cents),
    money(r.returned_cents),
    money(r.paid_cents),
    money(r.due_cents),
    r.due_cents < 0 ? "待退款" : r.due_cents === 0 ? "已结清" : "未结清",
  ];
}
const ledger = computed(() => finance && !history.value);
const rows = computed(() =>
  (ledger.value ? orders(section.value) : props.db[table.value])
    .filter((r) => count || finance || r.kind === kind)
    .map((r) => ({ r, values: cells(r) }))
    .filter((x) =>
      x.values
        .join(" ")
        .toLowerCase()
        .includes(query.value.trim().toLowerCase()),
    ),
);
const stock = (wh, pid) =>
  props.db.stocks.find((x) => x.warehouse_id === wh && x.product_id === pid)
    ?.qty ?? 0;
const available = (o) => o.items.filter((x) => x.fulfilled_qty > (x.returned_qty || 0));
const eligible = computed(() =>
  orders(kind).filter((o) => available(o).length),
);
const current = computed(() => find(kind, form.value?.order_id));
const item = computed(() =>
  current.value?.items.find((x) => x.product_id === form.value?.product_id),
);
const balance = pid => props.db.stocks.find(s => s.warehouse_id ===
  (count ? form.value?.warehouse_id : current.value?.warehouse_id) && s.product_id === pid);
const reserved = computed(() => balance(form.value?.product_id)?.reserved ?? 0);
const refundable = line => {
  const remaining = line.fulfilled_qty - (line.returned_qty || 0);
  if (kind === "sales") return remaining;
  const row = balance(line.product_id);
  return Math.min(remaining,row?.available ?? row?.qty ?? 0);
};
const maxQty = computed(() => item.value ? refundable(item.value) : 0);
function resetCount() {
  const f = form.value;
  f.expected = stock(f.warehouse_id, f.product_id);
  f.actual = "";
}
function open(r) {
  if (finance)
    form.value = {
      kind: section.value,
      order_id: r.id,
      amount: (Math.abs(r.due_cents) / 100).toFixed(2),
      due: r.due_cents,
      reason: "",
    };
  else if (count) {
    form.value = { warehouse_id: 1, product_id: "", reason: "" };
    resetCount();
  } else
    form.value = { kind, order_id: "", product_id: "", qty: 1, reason: "" };
}
async function save() {
  let data = form.value;
  if (finance) {
    const { amount, due, ...rest } = data;
    data = { ...rest, cents: Math.sign(due) * Math.round(amount * 100) };
  }
  if (await props.run(finance ? "payments" : table.value, data))
    form.value = null;
}
</script>

<template>
  <div class="title">
    <h1>{{ title }}</h1>
    <i />
    <button v-if="!finance" class="primary" @click="open()">
      <Plus />新增{{ title }}
    </button>
  </div>
  <div class="totals" v-if="finance">
    <section
      class="card"
      v-for="(t, i) in ['应收客户', '应退客户', '应付供应商', '应收供应商退款']"
      :key="t"
    >
      {{ t }}<strong>¥ {{ money(totals[i]) }}</strong>
    </section>
  </div>
  <section class="card">
    <div class="flex tools">
      <template v-if="finance">
        <button
          v-for="(t, k) in {
            sales: '应收账款',
            purchases: '应付账款',
            payments: '收支流水',
          }"
          :key="k"
          :class="{ active: section === k }"
          @click="
            section = k;
            query = '';
          "
        >
          {{ t }}
        </button>
      </template>
      <Search /><input
        placeholder="搜索单号或明细"
        v-model="query"
      /><i /><small>共 {{ rows.length }} 条</small>
    </div>
    <div class="scroll">
      <table>
        <thead>
          <tr>
            <th v-for="h in headers" :key="h">{{ h }}</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="{ r, values } in rows" :key="r.id">
            <td v-for="(v, i) in values" :key="i">
              <span
                v-if="ledger && i === 6"
                class="tag"
                :class="{ warn: r.due_cents < 0 }"
                >{{ v }}</span
              ><template v-else>{{ v === "" ? "—" : v }}</template>
            </td>
            <td v-if="ledger">
              <button v-if="r.due_cents" @click="open(r)">
                登记{{ payLabel(section, r.due_cents) }}</button
              ><template v-else>—</template>
            </td>
            <td v-else>
              <button @click="printDocument(table, r, db)">打印</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="!rows.length">
      {{
        query
          ? "没有匹配的记录"
          : ledger
            ? "订单发货或采购入库后会在此显示"
            : "暂无记录"
      }}
    </p>
    <p v-if="error && !form" class="error">{{ error }}</p>
  </section>
  <div v-if="form" class="overlay">
    <form class="card ops" @submit.prevent="save">
      <h3>
        {{ finance ? "登记" + payLabel(form.kind, form.due) : "新增" + title
        }}<i /><button type="button" aria-label="关闭" @click="form = null">
          <X />
        </button>
      </h3>
      <template v-if="count">
        <label
          >仓库<select
            required
            v-model="form.warehouse_id"
            @change="resetCount"
          >
            <option v-for="w in db.warehouses" :value="w.id">
              {{ w.name }}
            </option>
          </select></label
        >
        <label
          >商品<select required v-model="form.product_id" @change="resetCount">
            <option disabled value="">请选择商品</option>
            <option v-for="p in db.products" :value="p.id">
              {{ p.name }} · {{ p.sku }}
            </option>
          </select></label
        >
        <label
          >实盘数量<input
            required
            :min="reserved"
            step="1"
            type="number"
            v-model="form.actual"
        /></label>
        <p v-if="form.product_id">
          账面 {{ form.expected }}　预留 {{reserved}}　差异
          {{
            form.actual === "" ? "—" : form.actual - form.expected
          }}　确认后立即调整库存
        </p>
        <p class="error" v-if="form.actual!=='' && form.actual<reserved">实盘数量低于预留数量，请先核对并释放相关销售预留。</p>
      </template>
      <template v-else-if="finance">
        <p>
          {{ find(form.kind, form.order_id).no }}　{{
            partner(form.kind, find(form.kind, form.order_id))
          }}
        </p>
        <label
          >金额（元）<input
            type="number"
            required
            min="0.01"
            step="0.01"
            :max="Math.abs(form.due) / 100"
            v-model="form.amount"
        /></label>
        <p>本次最多可登记 ¥ {{ money(Math.abs(form.due)) }}，仅记录账款。</p>
      </template>
      <template v-else>
        <label
          >原单<select
            required
            v-model="form.order_id"
            @change="
              form.product_id = '';
              form.qty = 1;
            "
          >
            <option disabled value="">
              请选择已{{ kind === "sales" ? "发货" : "入库" }}的订单
            </option>
            <option v-for="o in eligible" :value="o.id">
              {{ o.no }} · {{ partner(kind, o) }} ·
              {{ name("warehouses", o.warehouse_id) }}
            </option>
          </select></label
        >
        <p v-if="!eligible.length">
          暂无可退货订单，请先完成{{ kind === "sales" ? "发货" : "入库" }}。
        </p>
        <template v-if="current">
          <label
            >商品<select
              required
              v-model="form.product_id"
              @change="form.qty = 1"
            >
              <option disabled value="">请选择商品</option>
              <option v-for="x in available(current)" :value="x.product_id">
                {{ name("products", x.product_id) }} · 可退
                {{ refundable(x) }}
              </option>
            </select></label
          >
          <label
            >退货数量<input
              required
              type="number"
              min="1"
              step="1"
              :max="maxQty"
              v-model="form.qty"
          /></label>
          <p v-if="item && kind==='purchases'" :class="{error:form.qty>maxQty}">本仓可用 {{balance(item.product_id)?.available??0}}，已预留 {{reserved}}，本次最多可退 {{maxQty}}。</p>
          <p v-if="item">
            退货金额 ¥
            {{ money(Math.round(item.price * 100) * form.qty) }}　确认后原仓{{
              kind === "sales" ? "入库" : "出库"
            }}并更新账款
          </p>
        </template>
      </template>
      <label
        >备注<input
          v-model.trim="form.reason"
          placeholder="选填"
          maxlength="100"
      /></label>
      <p v-if="error" class="error">{{ error }}</p>
      <button class="primary" :disabled="busy || (count && form.actual<reserved) || (!count && !finance && (!item || form.qty>maxQty))">
        确认登记
      </button>
    </form>
  </div>
</template>

<style scoped>
.totals {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 14px;
  margin-bottom: 18px;
  color: #637592;
}
.totals strong {
  display: block;
  margin-top: 10px;
  font-size: 22px;
  color: #172943;
  overflow-wrap: anywhere;
}
.tools {
  margin-bottom: 18px;
  flex-wrap: wrap;
}
.tools input {
  width: 200px;
}
form.ops {
  width: min(490px, 94vw);
}
.ops p:not(.error) {
  background: #f0f6ff;
  padding: 12px;
  border-radius: 8px;
  color: #305a99;
}
</style>
