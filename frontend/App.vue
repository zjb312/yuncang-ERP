<script setup>
import Management from "./Management.vue";
import Reports from "./Reports.vue";
import ScanPanel from "./ScanPanel.vue";
import Workforce from "./Workforce.vue";
import { ChartColumn, ScanBarcode, ShieldCheck, History, UserCog, CalendarCheck, Coins } from "lucide-vue-next";
const panels = {
  approvals: Management, users: Management, audit: Management, scan: ScanPanel,
  reports: Reports, attendance: Workforce, payroll: Workforce,
};
import ExcelPanel from "./ExcelPanel.vue";
import Operations from "./Operations.vue";
import { printDocument } from "./print.js";
import Production from "./Production.vue";
import { ref, computed, onMounted } from "vue";
import {
  Layers,
  Undo2,
  Redo2,
  ClipboardCheck,
  Wallet,
  FileSpreadsheet,
  Warehouse,
  Tags,
  ClipboardList,
  Repeat2,
  LayoutDashboard,
  ShoppingCart,
  PackageOpen,
  Factory,
  Boxes,
  ArrowLeftRight,
  Users,
  Contact,
  Truck,
  LogOut,
  Plus,
  Search,
  RefreshCw,
  ArrowRight,
  Menu,
  ChevronRight,
  TriangleAlert,
  CalendarDays,
  X,
} from "lucide-vue-next";
const pages = {
  home: ["工作台", LayoutDashboard],
  reports: ["经营分析", ChartColumn],
  approvals: ["审批中心", ShieldCheck],
  sales: [
    "销售订单",
    ShoppingCart,
    "no partner_id warehouse_id product_id qty price amount approval status created_at",
    "业务管理",
  ],
  purchases: [
    "采购订单",
    PackageOpen,
    "no partner_id warehouse_id product_id qty price amount approval status created_at",
  ],
  saleReturns: ["销售退货", Undo2],
  purchaseReturns: ["采购退货", Redo2],
  finance: ["财务管理", Wallet],
  production: [
    "生产工单",
    Factory,
    "no product_id qty material_id material_qty status created_at",
  ],
  boms: ["物料清单", ClipboardList],
  products: [
    "商品库存",
    Boxes,
    "sku name category_id unit stock min_stock warning",
    "仓储管理",
  ],
  scan: ["扫码出入库", ScanBarcode],
  counts: ["库存盘点", ClipboardCheck],
  transfers: [
    "仓库调拨",
    Repeat2,
    "no from_id to_id product_id qty created_at",
  ],
  movements: [
    "库存流水",
    ArrowLeftRight,
    "created_at warehouse_id product_id qty balance reason",
  ],
  warehouses: ["仓库管理", Warehouse, "name"],
  categories: ["商品分类", Tags, "name"],
  customers: ["客户管理", Contact, "name contact phone", "企业资料"],
  suppliers: ["供应商管理", Truck, "name contact phone"],
  employees: ["人事管理", Users, "name department position phone"],
  attendance: ["考勤管理", CalendarCheck],
  payroll: ["薪资管理", Coins],
  users: ["账号权限", UserCog, null, "系统管理"],
  audit: ["操作审计", History],
  excel: ["Excel 导入导出", FileSpreadsheet],
};
const menus = computed(() => {
  const role = db.value.me.role;
  const hr = ["employees", "attendance", "payroll"];
  const allow = k => {
    if (role === "admin" || k === "home") return true;
    if (role === "hr") return hr.includes(k);
    if (role === "finance") return ["finance","reports"].includes(k);
    if (hr.includes(k) || k === "users") return false;
    return role === "manager" || (role === "operator" && !["reports","finance","approvals","audit","excel"].includes(k));
  };
  return Object.fromEntries(Object.entries(pages).filter(([k])=>allow(k)));
});
const fields = {
  approval: "审批",
  no: "单据编号",
  warehouse_id: "仓库",
  category_id: "商品分类",
  from_id: "调出仓库",
  to_id: "调入仓库",
  local_stock: "本仓库存",
  product_id: "商品",
  qty: "数量",
  price: "单价 (元)",
  amount: "金额 (元)",
  status: "状态",
  created_at: "创建时间",
  material_id: "原料",
  material_qty: "总耗料",
  sku: "商品编码",
  name: "名称",
  unit: "单位",
  stock: "总库存",
  min_stock: "安全库存",
  warning: "库存状态",
  balance: "本仓结存",
  reason: "变动原因",
  contact: "联系人",
  phone: "联系电话",
  department: "部门",
  position: "岗位",
};
const actions = {
  待发货: ["ship", "确认发货"],
  待入库: ["receive", "确认入库"],
  待生产: ["start", "领料开工"],
  生产中: ["finish", "完工入库"],
};
const db = ref(null),
  tab = ref("home"),
  keyword = ref(""),
  form = ref(null),
  busy = ref(false),
  error = ref(""),
  mobile = ref(false);
const login = ref({ username: "admin", password: "" });
const page = computed(() => pages[tab.value]);
const warehouse = ref(0);
const category = ref(0);
const editing = ref(null);
const cols = computed(() => {
  const keys = page.value[2]?.split(" ") || [];
  if (tab.value === "products" && warehouse.value)
    keys.splice(keys.indexOf("stock"), 0, "local_stock");
  return keys;
});
const stocks = computed(
  () =>
    new Map(
      db.value.stocks.map((x) => [x.warehouse_id + ":" + x.product_id, x.qty]),
    ),
);
const stockAt = (w, id) => stocks.value.get(w + ":" + id) ?? 0;
function openForm(row = null) {
  editing.value = row;
  error.value = "";
  const location = warehouse.value || 1;
  if (row) form.value = { category_id: row.category_id ?? null };
  else if (trade.value)
    form.value = { items: [newItem()], warehouse_id: location };
  else if (tab.value === "products")
    form.value = {
      warehouse_id: location,
      stock: 0,
      min_stock: 0,
      category_id: category.value > 0 ? category.value : null,
    };
  else if (tab.value === "movements") form.value = { warehouse_id: location };
  else if (tab.value === "transfers") form.value = { from_id: location };
  else form.value = {};
}
function save() {
  if (tab.value === "transfers") {
    if (form.value.from_id === form.value.to_id) {
      error.value = "调入和调出仓库不能相同";
      return;
    }
    if (!confirm("保存后将立即调拨库存，确定继续？")) return;
  }
  run(
    editing.value ? "products/" + editing.value.id + "/categorize" : tab.value,
    form.value,
  );
}
const trade = computed(() => ["sales", "purchases"].includes(tab.value));
const newItem = () => ({ product_id: "", qty: 1, price: "" });
const product = (id) => db.value.products.find((x) => x.id === id);
function total(items) {
  // 整数分累加，避免逐行浮点误差。
  let cents = 0n;
  for (const { price, qty } of items) {
    if (price >= 0 && price <= 1e9 && Number.isInteger(qty) && qty > 0)
      cents += BigInt(Math.round(price * 100)) * BigInt(qty);
  }
  return String(cents / 100n) + "." + String(cents % 100n).padStart(2, "0");
}
const inputs = computed(() =>
  editing.value
    ? ["category_id"]
    : trade.value
      ? ["partner_id", "warehouse_id"]
      : tab.value === "products"
        ? [
            "sku",
            "name",
            "category_id",
            "unit",
            "warehouse_id",
            "stock",
            "min_stock",
          ]
        : cols.value.filter(
            (k) =>
              ![
                "no",
                "approval",
                "status",
                "created_at",
                "amount",
                "warning",
                "balance",
              ].includes(k),
          ),
);
const label = (k) =>
  k === "partner_id"
    ? tab.value === "sales"
      ? "客户"
      : "供应商"
    : k === "name" && tab.value === "employees"
      ? "姓名"
      : fields[k];
const options = (k, t) =>
  k === "category_id"
    ? db.value.categories
    : ["warehouse_id", "from_id", "to_id"].includes(k)
      ? db.value.warehouses
      : k === "partner_id"
        ? db.value[t === "sales" ? "customers" : "suppliers"]
        : db.value.products;
const numeric = (k) =>
  ["qty", "price", "stock", "min_stock", "material_qty"].includes(k);
function display(r, k, t = tab.value) {
  if (k === "approval" && r.status === "已取消" && r.approval === "待审批") return "—";
  if (k === "status" && r.approval && r.approval !== "已批准" && r.status !== "已取消") return "未执行";
  if (k === "approval" && r.review_note) return r.approval + "\n" + r.review_note;
  if (k === "local_stock") return stockAt(warehouse.value, r.id);
  if (k === "category_id" && !r[k]) return "未分类";
  if (r.items) {
    if (k === "amount") return total(r.items);
    if (k === "qty" || k === "product_id" || k === "price")
      return r.items.map((item) => display(item, k, t)).join("\n");
  }
  if (k.endsWith("_id"))
    return options(k, t).find((x) => x.id === r[k])?.name || "—";
  if (k === "amount" || k === "price")
    return (r.price * (k === "price" ? 1 : r.qty)).toFixed(2);
  if (k === "warning") return r.stock <= r.min_stock ? "库存偏低" : "正常";
  return r[k] ?? "—";
}
const rows = computed(() =>
  db.value[tab.value]
    .filter((r) => {
      if (tab.value === "products")
        return !category.value || (r.category_id ?? -1) === category.value;
      if (!warehouse.value) return true;
      if (tab.value === "transfers")
        return [r.from_id, r.to_id].includes(warehouse.value);
      return r.warehouse_id === warehouse.value;
    })
    .filter(
      (r) =>
        r.items?.some((item) =>
          product(item.product_id)
            ?.sku.toLowerCase()
            .includes(keyword.value.trim().toLowerCase()),
        ) ||
        cols.value.some((k) =>
          String(display(r, k))
            .toLowerCase()
            .includes(keyword.value.trim().toLowerCase()),
        ),
    ),
);
function viewProducts(id) {
  const byWarehouse = tab.value === "warehouses";
  go("products");
  if (byWarehouse) warehouse.value = id;
  else category.value = id;
}
function countProducts(id) {
  if (tab.value === "warehouses")
    return db.value.stocks.filter((x) => x.warehouse_id === id && x.qty > 0)
      .length;
  return db.value.products.filter((x) => x.category_id === id).length;
}
const low = computed(() =>
  db.value.products.filter((x) => x.stock <= x.min_stock),
);
const stats = computed(() => [
  [
    "待发货订单",
    db.value.sales.filter((x) => x.status === "待发货" && x.approval === "已批准").length,
    "sales",
    ShoppingCart,
  ],
  [
    "待入库采购",
    db.value.purchases.filter((x) => x.status === "待入库" && x.approval === "已批准").length,
    "purchases",
    PackageOpen,
  ],
  [
    "生产中工单",
    db.value.production.filter((x) => x.status === "生产中").length,
    "production",
    Factory,
  ],
  ["低库存商品", low.value.length, "products", TriangleAlert],
]);
const day = (i) =>
  new Date(Date.now() + 28800000 - i * 86400000).toISOString().slice(0, 10);
const chart = computed(() =>
  Array.from({ length: 7 }, (_, i) => {
    const date = day(6 - i),
      items = db.value.movements.filter((x) => x.created_at.startsWith(date));
    return {
      date,
      values: [1, -1].map((sign) =>
        items.reduce((n, x) => n + Math.max(0, x.qty * sign), 0),
      ),
    };
  }),
);
const step = computed(() =>
  Math.ceil(Math.max(4, ...chart.value.flatMap((d) => d.values)) / 4),
);
async function api(path, data) {
  const res = await fetch("/api/" + path, {
    method: data ? "POST" : "GET",
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + sessionStorage.token,
    },
    body: JSON.stringify(data),
  });
  if (res.status === 401) {
    delete sessionStorage.token;
    db.value = null;
    form.value = null;
  }
  const obj = await res.json();
  if (!res.ok)
    throw Error(typeof obj.detail === "string" ? obj.detail : "请检查输入内容");
  return obj;
}
function go(t) {
  warehouse.value = category.value = 0;
  editing.value = null;
  tab.value = t;
  mobile.value = false;
  keyword.value = "";
  error.value = "";
}
async function run(path, data) {
  if (busy.value) return;
  busy.value = true;
  error.value = "";
  try {
    if (path) {
      const out = await api(path, data);
      if (path === "login") {
        sessionStorage.token = out.token;
        login.value.password = "";
      }
      form.value = null;
      if (path === "logout") {
        delete sessionStorage.token;
        db.value = null;
        go("home");
        return;
      }
    }
    db.value = await api("state");
    if (!menus.value[tab.value]) go("home");
    return true;
  } catch (e) {
    error.value = e.message;
    return false;
  } finally {
    busy.value = false;
  }
}
function change(row, action) {
  if (confirm("确定" + action[1] + " " + row.no + "？"))
    run(tab.value + "/" + row.id + "/" + action[0], {});
}
onMounted(() => {
  if (sessionStorage.token) run();
});
</script>
<template>
  <section v-if="!db" class="login">
    <form class="card" @submit.prevent="run('login', login)">
      <h1><Layers /> 云仓 ERP</h1>
      <p>登录企业管理工作台</p>
      <label
        >账号<input
          required
          v-model.trim="login.username"
          autocomplete="username"
      /></label>
      <label
        >密码<input
          required
          type="password"
          v-model="login.password"
          autocomplete="current-password"
      /></label>
      <p class="error">{{ error }}</p>
      <button class="primary" :disabled="busy">登 录</button>
    </form>
  </section>
  <template v-else>
    <aside :class="{ open: mobile }">
      <h2><Layers /> 云仓 ERP <X class="mobile" @click="mobile = false" /></h2>
      <template v-for="(v, k) in menus" :key="k">
        <small v-if="v[3]">{{ v[3] }}</small>
        <button @click="go(k)" :class="{ active: tab === k }">
          <component :is="v[1]" />{{ v[0] }}
        </button>
      </template>
      <footer>云仓管理系统</footer>
    </aside>
    <main>
      <header>
        <Menu class="mobile" @click="mobile = true" />云仓 ERP <ChevronRight />
        <strong>{{ page[0] }}</strong><i /><button title="刷新" @click="run()">
          <RefreshCw /></button
        ><b class="avatar">{{ db.me.username[0].toUpperCase() }}</b> {{ db.me.username }}
        <button title="退出登录" @click="run('logout', {})"><LogOut /></button>
      </header>
      <article>
        <component v-if="panels[tab]" :is="panels[tab]" :key="tab" :tab="tab" :db="db" :run="run" :busy="busy" :error="error" />
        <ExcelPanel v-else-if="tab === 'excel'" :db="db" :run="run" />
        <Operations
          v-else-if="
            ['saleReturns', 'purchaseReturns', 'counts', 'finance'].includes(
              tab,
            )
          "
          :key="tab"
          :tab="tab"
          :title="page[0]"
          :db="db"
          :busy="busy"
          :error="error"
          :run="run"
        />
        <Production
          v-else-if="['production', 'boms'].includes(tab)"
          :key="tab"
          :tab="tab"
          :db="db"
          :busy="busy"
          :error="error"
          :run="run"
        />
        <template v-else>
          <div class="title">
            <h1>{{ tab === "home" ? "运营概览" : page[0] }}</h1>
            <i />
            <span v-if="tab === 'home'"><CalendarDays /> {{ day(0) }}</span>
            <button v-else class="primary" @click="openForm()">
              <Plus />{{
                tab === "movements"
                  ? "调整库存"
                  : "新增" +
                    page[0]
                      .replace("管理", "")
                      .replace("人事", "员工")
                      .replace("库存", "")
              }}
            </button>
          </div>
          <p class="error" v-if="error && !form">{{ error }}</p>
          <section v-if="tab === 'home' && ['hr','finance'].includes(db.me.role)" class="card">
            <h3>常用功能</h3>
            <template v-for="(value,key) in menus">
              <button v-if="key !== 'home'" @click="go(key)"><component :is="value[1]"/>{{value[0]}}<ArrowRight/></button>
            </template>
          </section>
          <template v-else-if="tab === 'home'">
            <div class="stats">
              <button
                class="card"
                v-for="[title, n, key, icon] in stats"
                @click="go(key)"
              >
                <component :is="icon" />
                <div>
                  {{ title }}<strong>{{ n }}</strong>
                </div>
                <i /><ChevronRight />
              </button>
            </div>
            <div class="grid">
              <section class="card">
                <h3>
                  近七日出入库 <i /><small>● 入库　<em>● 出库</em></small>
                </h3>
                <div class="chart">
                  <div
                    v-for="n in 5"
                    class="line"
                    :style="{ bottom: (n - 1) * 25 + '%' }"
                  >
                    <small>{{ step * (n - 1) }}</small>
                  </div>
                  <div class="bars" v-for="d in chart">
                    <div
                      v-for="(n, j) in d.values"
                      :style="{ height: (n / step) * 25 + '%' }"
                      :title="(j ? '出库 ' : '入库 ') + n"
                    ></div>
                    <small>{{ d.date.slice(5) }}</small>
                  </div>
                </div>
              </section>
              <section class="card">
                <h3>
                  库存预警 <i /><button @click="go('products')">
                    全部库存 <ArrowRight />
                  </button>
                </h3>
                <div class="alert" v-for="x in low.slice(0, 4)">
                  <Boxes />{{ x.name }}<i /><b>剩 {{ x.stock }} {{ x.unit }}</b>
                </div>
                <p v-if="!low.length">库存充足</p>
              </section>
            </div>
            <section class="card">
              <h3>
                最近销售订单<i /><button @click="go('sales')">
                  全部订单 <ArrowRight />
                </button>
              </h3>
              <div class="scroll">
                <table>
                  <thead>
                    <tr>
                      <th
                        v-for="t in [
                          '订单编号',
                          '客户',
                          '商品',
                          '数量',
                          '金额 (元)',
                          '状态',
                        ]"
                      >
                        {{ t }}
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="r in db.sales.slice(0, 5)">
                      <td
                        v-for="k in [
                          'no',
                          'partner_id',
                          'product_id',
                          'qty',
                          'amount',
                          'status',
                        ]"
                      >
                        <span :class="{ tag: k === 'status' }">{{
                          k === "status" && r.status !== "已取消" && r.approval !== "已批准"
                            ? r.approval : display(r, k, "sales")
                        }}</span>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <p v-if="!db.sales.length">暂无订单</p>
            </section>
          </template>
          <section v-else class="card">
            <h3 class="filters">
              <Search /><input v-model="keyword" placeholder="搜索当前列表" />
              <select
                v-if="tab === 'products'"
                v-model="category"
                aria-label="筛选分类"
              >
                <option :value="0">全部分类</option>
                <option :value="-1">未分类</option>
                <option v-for="c in db.categories" :value="c.id">
                  {{ c.name }}
                </option>
              </select>
              <select
                v-if="
                  trade || ['products', 'movements', 'transfers'].includes(tab)
                "
                v-model="warehouse"
                aria-label="筛选仓库"
              >
                <option :value="0">全部仓库</option>
                <option v-for="w in db.warehouses" :value="w.id">
                  {{ w.name }}
                </option>
              </select>
              <i /><small>共 {{ rows.length }} 条</small>
            </h3>
            <div class="scroll">
              <table>
                <thead>
                  <tr>
                    <th v-for="k in cols">{{ label(k) }}</th>
                    <th v-if="['categories', 'warehouses'].includes(tab)">
                      {{ tab === "categories" ? "商品种类" : "在库商品种类" }}
                    </th>
                    <th
                      v-if="
                        trade ||
                        [
                          'products',
                          'categories',
                          'warehouses',
                          'transfers',
                        ].includes(tab)
                      "
                    >
                      操作
                    </th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="r in rows" :key="r.id">
                    <td v-for="k in cols">
                      <span
                        :class="{
                          tag: ['status', 'warning', 'approval'].includes(k),
                          warn: ['库存偏低','待审批','已驳回'].includes(display(r, k)),
                        }"
                        >{{ display(r, k) }}</span
                      >
                    </td>
                    <template v-if="['categories', 'warehouses'].includes(tab)">
                      <td>{{ countProducts(r.id) }}</td>
                      <td>
                        <button @click="viewProducts(r.id)">
                          查看商品 <ArrowRight />
                        </button>
                      </td>
                    </template>
                    <td v-if="tab === 'products'">
                      <button @click="openForm(r)">修改分类</button>
                    </td>
                    <td v-if="trade || tab === 'transfers'">
                      <div class="flex">
                        <div v-if="actions[r.status]" class="flex">
                          <button v-if="r.approval === '已批准'" @click="change(r, actions[r.status])">
                            {{ actions[r.status][1] }}</button>
                          <button v-else-if="menus.approvals && r.approval === '待审批'" @click="go('approvals')">去审批</button>
                          <button
                            v-if="r.status !== '生产中'"
                            @click="change(r, ['cancel', '取消'])"
                          >
                            取消
                          </button>
                        </div>
                        <button @click="printDocument(tab, r, db)">打印</button>
                      </div>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p v-if="!rows.length">暂无符合条件的数据</p>
          </section>
        </template>
      </article>
    </main>
    <div v-if="form" class="overlay">
      <form class="card" :class="{ trade }" @submit.prevent="save">
        <h3>
          {{
            editing
              ? "修改分类 · " + editing.name
              : tab === "movements"
                ? "调整库存"
                : "新增记录 · " + page[0]
          }}<i /><button
            type="button"
            @click="
              form = null;
              error = '';
            "
          >
            <X />
          </button>
        </h3>
        <label v-for="k in inputs"
          >{{
            tab === "products" && k === "stock"
              ? "期初库存"
              : tab === "products" && k === "warehouse_id"
                ? "期初仓库"
                : label(k)
          }}{{
            tab === "movements" && k === "qty" ? "（正数入库，负数出库）" : ""
          }}
          <select
            v-if="k.endsWith('_id')"
            v-model="form[k]"
            :required="k !== 'category_id'"
          >
            <option v-if="k === 'category_id'" :value="null">未分类</option>
            <option
              v-for="x in options(k, tab)"
              :value="x.id"
              :disabled="k === 'to_id' && form.from_id === x.id"
            >
              {{ x.name }} {{ x.sku || "" }}
            </option>
          </select>
          <input
            v-else
            v-model="form[k]"
            :type="numeric(k) ? 'number' : 'text'"
            :step="k === 'price' ? 0.01 : 1"
            :min="
              numeric(k) && tab !== 'movements'
                ? ['qty', 'material_qty'].includes(k)
                  ? 1
                  : 0
                : undefined
            "
            required
          />
        </label>
        <p
          class="warehouse-note"
          v-if="tab === 'transfers' && db.warehouses.length < 2"
        >
          请先到仓库管理新增调入仓库。
        </p>
        <p
          class="warehouse-note"
          v-if="form.product_id && (form.from_id || form.warehouse_id)"
        >
          当前仓库存量　{{
            stockAt(form.from_id || form.warehouse_id, form.product_id)
          }}
          {{ product(form.product_id)?.unit }}
        </p>
        <template v-if="trade">
          <div class="flex detail-title">
            <strong>商品明细</strong><i />
            <button
              type="button"
              :disabled="form.items.length >= 100"
              @click="form.items.push(newItem())"
            >
              <Plus /> 添加商品
            </button>
          </div>
          <div
            class="order-line"
            v-for="(item, index) in form.items"
            :key="index"
          >
            <label
              >商品
              <select v-model="item.product_id" required>
                <option disabled value="">请选择商品</option>
                <option
                  v-for="x in db.products"
                  :key="x.id"
                  :value="x.id"
                  :disabled="
                    form.items.some(
                      (other) => other !== item && other.product_id === x.id,
                    )
                  "
                >
                  {{ x.name }} · {{ x.sku }} · 库存
                  {{ stockAt(form.warehouse_id, x.id) }}
                </option>
              </select>
            </label>
            <label
              >数量
              <input
                v-model="item.qty"
                type="number"
                min="1"
                max="1000000000"
                required
              />
            </label>
            <label
              >单价 (元)
              <input
                v-model="item.price"
                type="number"
                min="0"
                max="1000000000"
                step="0.01"
                placeholder="0.00"
                required
              />
            </label>
            <div class="subtotal">
              小计 (元)<strong>{{ total([item]) }}</strong>
            </div>
            <button
              type="button"
              :aria-label="'移除第' + (index + 1) + '行'"
              title="移除商品"
              :disabled="form.items.length === 1"
              @click="form.items.splice(index, 1)"
            >
              <X />
            </button>
          </div>
          <div class="flex order-total">
            共
            {{ form.items.filter((x) => x.product_id).length }}
            种商品<i />订单合计
            <strong>¥ {{ total(form.items) }}</strong>
          </div>
        </template>
        <p class="error">{{ error }}</p>
        <button class="primary" :disabled="busy">保存</button>
      </form>
    </div>
  </template>
</template>

<style scoped>
aside {scrollbar-width:thin;scrollbar-color:#365274 #11213b}
aside button {padding:8px 14px;margin-bottom:2px}
aside h2 {padding-bottom:16px}
aside small {margin-top:13px}
td span {max-width:240px; overflow-wrap:anywhere}
</style>
