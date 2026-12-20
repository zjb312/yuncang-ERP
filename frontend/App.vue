<script setup>
import Workspace from "./Workspace.vue";
import Dashboard from "./Dashboard.vue";
import LoginPage from "./LoginPage.vue";
import Reservations from "./Reservations.vue";
import StockDetail from "./StockDetail.vue";
import { PackageCheck } from "lucide-vue-next";
import Planning from "./Planning.vue";
import MasterData from "./MasterData.vue";
import Fulfillment from "./Fulfillment.vue";
import { PackageSearch, BookOpen, Printer, Ban } from "lucide-vue-next";
import Management from "./Management.vue";
import Reports from "./Reports.vue";
import ScanPanel from "./ScanPanel.vue";
import Workforce from "./Workforce.vue";
import { ChartColumn, ScanBarcode, ShieldCheck, History, UserCog, CalendarCheck, Coins } from "lucide-vue-next";
const panels = {
  planning: Planning, records: MasterData,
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
  reservations: ["预留与拣货", PackageCheck],
  planning: ["补货计划", PackageSearch],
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
  records: ["档案维护", BookOpen],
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
  local_stock: "本仓实存",
  reserved: "已预留",
  available: "可用库存",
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
const detail = ref(null), initialOrder = ref(null), stockDetail = ref(null);
function reserve(order){
  go("reservations");
  initialOrder.value=order.id;
}
function inspect(row) {
  error.value = "";
  detail.value = row;
}
const partial = row => ["部分发货","部分入库"].includes(row.status);
const actions = {
  部分发货: ["ship", "发完剩余"],
  部分入库: ["receive", "收完剩余"],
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
  error = ref("");
const page = computed(() => pages[tab.value]);
const warehouse = ref(0);
const progress = ref("");
function stage(order) {
  if(order.status==="已取消")return order.status;
  if(order.approval!=="已批准")return order.approval;
  return order.status;
}
const stages = computed(()=>trade.value ? [...new Set(db.value[tab.value].map(stage))] : []);
const category = ref(0);
const editing = ref(null);
const cols = computed(() => {
  const keys = page.value[2]?.split(" ") || [];
  if (tab.value === "products" && warehouse.value)
    keys.splice(keys.indexOf("stock"), 1, "local_stock");
  if (tab.value==="products") keys.splice(keys.indexOf("min_stock"),0,"reserved","available");
  return keys;
});
const stocks = computed(
  () =>
    new Map(
      db.value.stocks.map((x) => [x.warehouse_id + ":" + x.product_id, x.qty]),
    ),
);
const stockAt = (w, id) => stocks.value.get(w + ":" + id) ?? 0;
const reservations = computed(()=>{
  const map=new Map();
  for (const s of db.value.stocks) {
    map.set(s.warehouse_id+":"+s.product_id,s.reserved||0);
    map.set("0:"+s.product_id,(map.get("0:"+s.product_id)||0)+(s.reserved||0));
  }
  return map;
});
const reservedAt=(w,id)=>reservations.value.get(w+":"+id)||0;
const availableAt=(w,id)=>stockAt(w,id)-reservedAt(w,id);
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
  const f=form.value;
  if ((tab.value==="movements" && -f.qty>availableAt(f.warehouse_id,f.product_id)) ||
      (tab.value==="transfers" && f.qty>availableAt(f.from_id,f.product_id))){
    error.value="可用库存不足，请检查已预留数量。";
    return;
  }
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
  if (k === "approval") return r.approval;
  if(k==="reserved")return reservedAt(warehouse.value,r.id);
  if(k==="available")return (warehouse.value?stockAt(warehouse.value,r.id):r.stock)-reservedAt(warehouse.value,r.id);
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
      if (trade.value && progress.value && stage(r)!==progress.value) return false;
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
    form.value = detail.value = stockDetail.value = null;
    go("home");
  }
  const obj = await res.json();
  if (!res.ok)
    throw Error(typeof obj.detail === "string" ? obj.detail : "请检查输入内容");
  return obj;
}
function go(t,filter="") {
  initialOrder.value=stockDetail.value=detail.value=null;
  warehouse.value = category.value = 0;
  editing.value = null;
  tab.value = t;
  keyword.value = filter;
  progress.value = "";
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
    if (progress.value && !stages.value.includes(progress.value)) progress.value="";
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
  <LoginPage v-if="!db" :run="run" :busy="busy" :error="error"/>
  <template v-else>
    <Workspace :menus="menus" :db="db" :tab="tab" :go="go" :run="run" :busy="busy">
        <Dashboard v-if="tab==='home' && !['hr','finance'].includes(db.me.role)" :db="db" :go="go"/>
        <Reservations v-else-if="tab==='reservations'" :db="db" :run="run" :busy="busy" :error="error" :initial-order="initialOrder" @ship="inspect"/>
        <component v-else-if="panels[tab]" :is="panels[tab]" :key="tab" :tab="tab" :db="db" :run="run" :busy="busy" :error="error" />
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

            <button v-if="tab!=='home'" class="primary" @click="openForm()">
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
              <select v-if="trade" v-model="progress" aria-label="订单进度">
                <option value="">全部进度</option>
                <option v-for="s in stages" :value="s">{{s}}</option>
              </select>
              <i /><small>共 {{ rows.length }} 条</small>
            </h3>
            <div class="scroll">
              <table :class="{trades:trade}">
                <thead>
                  <tr>
                    <th v-for="k in cols">{{ trade && k === "qty" ? (tab === "sales" ? "已发 / 订购" : "已收 / 订购") : label(k) }}</th>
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
                    <td v-for="k in cols" :class="'col-'+k" :title="k==='approval' ? r.review_note : undefined">
                      <span
                        :class="{
                          done: ['已批准','已发货','已入库','正常'].includes(display(r,k)),
                          muted: ['未执行','已取消'].includes(display(r,k)),
                          tag: ['status', 'warning', 'approval'].includes(k),
                          warn: ['库存偏低','待审批','已驳回'].includes(display(r, k)),
                        }"
                        >{{ trade && k === "qty" ? r.items.map(i => (i.fulfilled_qty || 0) + " / " + i.qty).join("\n") : display(r, k) }}</span
                      >
                      <div v-if="trade && k==='qty' && partial(r)" class="meter" title="按订单数量计算的收发进度">
                        <div :style="{width:100*r.items.reduce((n,i)=>n+i.fulfilled_qty,0)/r.items.reduce((n,i)=>n+i.qty,0)+'%'}"></div>
                      </div>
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
                      <button @click="stockDetail=r">库存明细</button>
                      <button @click="openForm(r)">修改分类</button>
                    </td>
                    <td v-if="trade || tab === 'transfers'">
                      <div class="flex">
                        <div v-if="actions[r.status]" class="flex">
                          <button v-if="r.approval === '已批准'" @click="change(r, actions[r.status])">
                            {{ actions[r.status][1] }}</button>
                          <button v-else-if="menus.approvals && r.approval === '待审批'" @click="go('approvals')">去审批</button>
                        </div>
                        <button v-if="trade" @click="inspect(r)" :title="actions[r.status] && r.approval==='已批准'?'分批收发与履约明细':'履约明细'">{{actions[r.status] && r.approval==='已批准'?(tab==='sales'?'分批发货':'分批入库'):'履约明细'}}</button>
                        <button v-if="tab==='sales' && actions[r.status] && r.approval==='已批准'" @click="reserve(r)" class="row-icon" title="预留与拣货" aria-label="预留与拣货"><PackageCheck/></button>
                        <button class="row-icon" title="打印" aria-label="打印" @click="printDocument(tab, r, db)"><Printer/></button>
                        <button v-if="actions[r.status]&&!partial(r)" class="row-icon cancel-order" title="取消订单" aria-label="取消订单" @click="change(r, ['cancel','取消'])"><Ban/></button>
                      </div>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p v-if="!rows.length">暂无符合条件的数据</p>
          </section>
        </template>
    </Workspace>
    <StockDetail v-if="stockDetail" :product="stockDetail" :db="db" @close="stockDetail=null" @reserve="reserve"/>
    <Fulfillment v-if="detail" :order="detail" :tab="tab==='reservations'?'sales':tab" :db="db" :run="run" :error="error" :busy="busy" @close="detail = null; error = ''"/>
    <div v-if="form" class="overlay">
      <form class="card entry-form" :class="{ trade, wide: !editing && inputs.length > 3 }" @submit.prevent="save"
            role="dialog" aria-modal="true" aria-labelledby="entry-title" @keydown.esc="!busy && (form = null, error = '')">
        <h3 id="entry-title">
          {{
            editing
              ? "修改分类 · " + editing.name
              : tab === "movements"
                ? "调整库存"
                : "新增" + page[0].replace("管理", "").replace("商品库存", "商品")
          }}<i /><button
            type="button" aria-label="关闭" :disabled="busy"
            @click="
              form = null;
              error = '';
            "
          >
            <X />
          </button>
        </h3>
        <div class="entry-body">
        <div class="entry-fields">
        <template v-for="k in inputs" :key="k">
          <strong class="entry-divider" v-if="k === 'warehouse_id' && tab === 'products'">库存设置</strong>
        <label :class="{full: k === 'warehouse_id' && tab === 'products'}"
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
            <option v-if="k !== 'category_id'" disabled :value="undefined">请选择{{ label(k) }}</option>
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
            :placeholder="numeric(k) ? '请输入数量' : '请输入' + label(k)"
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
        </template>
        </div>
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
            <strong>商品明细</strong><small>{{ form.items.length }} / 100</small><i />
            <button
              type="button"
              :disabled="form.items.length >= 100"
              @click="form.items.push(newItem())"
            >
              <Plus /> 添加商品
            </button>
          </div>
          <div class="line-head" aria-hidden="true">
            <span>序号</span><span>商品</span><span>数量</span><span>单价（元）</span><span>小计（元）</span>
          </div>
          <div
            class="order-line"
            v-for="(item, index) in form.items"
            :key="index"
          >
            <span class="line-no">{{ index + 1 }}</span>
            <label><span class="line-label">商品</span>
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
                  {{ x.name }} · {{ x.sku }} · 可用
                  {{ availableAt(form.warehouse_id, x.id) }}
                </option>
              </select>
            </label>
            <label><span class="line-label">数量</span>
              <input
                v-model="item.qty"
                type="number"
                min="1"
                max="1000000000"
                required
              />
            </label>
            <label><span class="line-label">单价（元）</span>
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
              <span class="line-label">小计（元）</span><strong>{{ total([item]) }}</strong>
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
          <button type="button" class="extra-line" v-if="form.items.length > 4" :disabled="form.items.length >= 100" @click="form.items.push(newItem())"><Plus/>继续添加</button>
        </template>
        </div>
        <div class="entry-footer">
          <p class="error" role="alert" v-if="error">{{ error }}</p>
          <div v-if="trade" class="flex order-total">
            共
            {{ form.items.filter((x) => x.product_id).length }}
            种商品<i />订单合计
            <strong>¥ {{ total(form.items) }}</strong>
          </div>
          <div class="form-actions">
            <button type="button" :disabled="busy" @click="form = null; error = ''">取消</button>
            <button class="primary" :disabled="busy">{{ busy ? '保存中…' : '保存' }}</button>
          </div>
        </div>
      </form>
    </div>
  </template>
</template>

<style scoped>
td span {max-width:240px;overflow-wrap:anywhere}
.trades :is(td,th){padding:13px 9px;font-size:13px}
.trades td:last-child>.flex{max-width:225px;flex-wrap:wrap;gap:3px}
.trades td:last-child .flex .flex{gap:2px}
.trades td:last-child button{padding:5px 4px;font-size:12px}
.trades td:last-child{background:white}
.trades td:last-child .row-icon{color:#63748b;padding:6px}
.trades .row-icon svg{width:15px;height:15px}
.trades td:last-child .row-icon:hover{color:#2658d5;box-shadow:none}
.trades td:last-child .cancel-order:hover{color:#ba382d;background:#fff0ee}
.trades td:last-child>.flex>.flex button{font-weight:600}
.trades tr:hover td:last-child{background:#f2f6fc}
.trades .col-created_at span{white-space:normal;max-width:85px;color:#748099;font-size:12px}
.trades .col-no span{font-weight:600;font-size:12px}
.meter{height:4px;border-radius:4px;background:#e9e9f9;margin-top:4px;overflow:hidden}
.meter div{height:100%;border-radius:4px;background:#2658d5;animation:fill-bar .6s ease both;transform-origin:left}
@keyframes fill-bar{from{transform:scaleX(0)}}
.col-available span{color:#08766a;font-weight:650}
.col-reserved span{color:#4a638b}
.trades .col-amount span{font-weight:650}
@media(min-width:850px){
  .trades :is(th,td):last-child{position:sticky;right:0;box-shadow:-4px 0 8px -7px #74849c}
}
</style>
