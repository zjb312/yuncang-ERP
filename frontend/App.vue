<script setup>
import { ref, computed, onMounted } from "vue";
import {
  Layers,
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
  sales: [
    "销售订单",
    ShoppingCart,
    "no partner_id product_id qty price amount status created_at",
    "业务管理",
  ],
  purchases: [
    "采购订单",
    PackageOpen,
    "no partner_id product_id qty price amount status created_at",
  ],
  production: [
    "生产工单",
    Factory,
    "no product_id qty material_id material_qty status created_at",
  ],
  products: [
    "商品库存",
    Boxes,
    "sku name unit stock min_stock warning",
    "仓储管理",
  ],
  movements: [
    "库存流水",
    ArrowLeftRight,
    "created_at product_id qty balance reason",
  ],
  customers: ["客户管理", Contact, "name contact phone", "企业资料"],
  suppliers: ["供应商管理", Truck, "name contact phone"],
  employees: ["人事管理", Users, "name department position phone"],
};
const fields = {
  no: "单据编号",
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
  stock: "库存数量",
  min_stock: "安全库存",
  warning: "库存状态",
  balance: "结存",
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
const cols = computed(() => page.value[2]?.split(" ") || []);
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
const inputs = computed(() => trade.value ? ["partner_id"] :
  cols.value.filter(
    (k) =>
      !["no", "status", "created_at", "amount", "warning", "balance"].includes(
        k,
      ),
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
  k === "partner_id"
    ? db.value[t === "sales" ? "customers" : "suppliers"]
    : db.value.products;
const numeric = (k) =>
  ["qty", "price", "stock", "min_stock", "material_qty"].includes(k);
function display(r, k, t = tab.value) {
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
  db.value[tab.value].filter((r) =>
    r.items?.some((item) =>
      product(item.product_id)?.sku.toLowerCase().includes(keyword.value.trim().toLowerCase())
    ) || cols.value.some((k) =>
      String(display(r, k))
        .toLowerCase()
        .includes(keyword.value.trim().toLowerCase()),
    ),
  ),
);
const low = computed(() =>
  db.value.products.filter((x) => x.stock <= x.min_stock),
);
const stats = computed(() => [
  [
    "待发货订单",
    db.value.sales.filter((x) => x.status === "待发货").length,
    "sales",
    ShoppingCart,
  ],
  [
    "待入库采购",
    db.value.purchases.filter((x) => x.status === "待入库").length,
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
  } catch (e) {
    error.value = e.message;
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
      <template v-for="(v, k) in pages" :key="k">
        <small v-if="v[3]">{{ v[3] }}</small>
        <button @click="go(k)" :class="{ active: tab === k }">
          <component :is="v[1]" />{{ v[0] }}
        </button>
      </template>
      <footer>云仓管理系统　v1.1</footer>
    </aside>
    <main>
      <header>
        <Menu class="mobile" @click="mobile = true" />云仓 ERP <ChevronRight />
        <strong>{{ page[0] }}</strong
        ><i /><button title="刷新" @click="run()"><RefreshCw /></button
        ><b class="avatar">A</b> admin
        <button title="退出登录" @click="run('logout', {})"><LogOut /></button>
      </header>
      <article>
        <div class="title">
          <h1>{{ tab === "home" ? "运营概览" : page[0] }}</h1>
          <i />
          <span v-if="tab === 'home'"><CalendarDays /> {{ day(0) }}</span>
          <button
            v-else
            class="primary"
            @click="
              form = trade ? { items: [newItem()] } : {};
              error = '';
            "
          >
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
        <template v-if="tab === 'home'">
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
                        display(r, k, "sales")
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
          <h3>
            <Search /><input
              v-model="keyword"
              placeholder="搜索当前列表"
            /><i /><small>共 {{ rows.length }} 条</small>
          </h3>
          <div class="scroll">
            <table>
              <thead>
                <tr>
                  <th v-for="k in cols">{{ label(k) }}</th>
                  <th v-if="cols.includes('status')">操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="r in rows" :key="r.id">
                  <td v-for="k in cols">
                    <span
                      :class="{
                        tag: ['status', 'warning'].includes(k),
                        warn: display(r, k) === '库存偏低',
                      }"
                      >{{ display(r, k) }}</span
                    >
                  </td>
                  <td v-if="cols.includes('status')">
                    <div v-if="actions[r.status]" class="flex">
                      <button @click="change(r, actions[r.status])">
                        {{ actions[r.status][1] }}</button
                      ><button
                        v-if="r.status !== '生产中'"
                        @click="change(r, ['cancel', '取消'])"
                      >
                        取消
                      </button>
                    </div>
                    <template v-else>—</template>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <p v-if="!rows.length">暂无符合条件的数据</p>
        </section>
      </article>
    </main>
    <div v-if="form" class="overlay">
      <form class="card" :class="{ trade }" @submit.prevent="run(tab, form)">
        <h3>
          {{ tab === "movements" ? "调整库存" : "新增记录 · " + page[0]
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
          >{{ label(k)
          }}{{
            tab === "movements" && k === "qty" ? "（正数入库，负数出库）" : ""
          }}
          <select v-if="k.endsWith('_id')" v-model="form[k]" required>
            <option v-for="x in options(k, tab)" :value="x.id">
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
        <template v-if="trade">
          <div class="flex detail-title">
            <strong>商品明细</strong><i />
            <button type="button" :disabled="form.items.length >= 100" @click="form.items.push(newItem())">
              <Plus /> 添加商品
            </button>
          </div>
          <div class="order-line" v-for="(item, index) in form.items" :key="index">
            <label>商品
              <select v-model="item.product_id" required>
                <option disabled value="">请选择商品</option>
                <option v-for="x in db.products" :key="x.id" :value="x.id"
                  :disabled="form.items.some(other => other !== item && other.product_id === x.id)">
                  {{ x.name }} · {{ x.sku }}
                </option>
              </select>
            </label>
            <label>数量
              <input v-model="item.qty" type="number" min="1" max="1000000000" required />
            </label>
            <label>单价 (元)
              <input v-model="item.price" type="number" min="0" max="1000000000" step="0.01" placeholder="0.00" required />
            </label>
            <div class="subtotal">小计 (元)<strong>{{ total([item]) }}</strong></div>
            <button type="button" :aria-label="'移除第' + (index+1) + '行'" title="移除商品"
              :disabled="form.items.length === 1" @click="form.items.splice(index, 1)">
              <X />
            </button>
          </div>
          <div class="flex order-total">
            共 {{ form.items.filter(x => x.product_id).length }} 种商品<i />订单合计
            <strong>¥ {{ total(form.items) }}</strong>
          </div>
        </template>
        <p class="error">{{ error }}</p>
        <button class="primary" :disabled="busy">保存</button>
      </form>
    </div>
  </template>
</template>
