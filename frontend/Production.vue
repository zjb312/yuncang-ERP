<script setup>
import { printDocument } from './print.js';
import { computed, ref } from "vue";
import { Search, Plus, Trash2, X } from "lucide-vue-next";

const props = defineProps({ tab: String, db: Object, run: Function, busy: Boolean, error: String });
const isBom = computed(() => props.tab === "boms");
const title = computed(() => isBom.value ? "物料清单" : "生产工单");
const query = ref("");
const status = ref("");
const form = ref(null);
const products = computed(() => new Map(props.db.products.map(p => [p.id, p])));
const product = id => products.value.get(id) || {};
const warehouse = id => props.db.warehouses.find(w => w.id === id)?.name;
const stock = computed(() => new Map(props.db.stocks.map(s => [s.warehouse_id + "/" + s.product_id, s.available ?? s.qty])));
const available = (wh, id) => stock.value.get(wh + "/" + id) || 0;
const materials = row => row.items || [{ material_id: row.material_id, qty: row.material_qty }];
const rows = computed(() => props.db[props.tab].filter(row => {
  if (status.value && status.value !== row.status) return false;
  const ids = [row.product_id, ...materials(row).map(i => i.material_id)];
  return [row.no, isBom.value ? "BOM-" + row.id : "", warehouse(row.warehouse_id), row.status,
    ...ids.flatMap(id => [product(id).name, product(id).sku])]
    .join(" ").toLowerCase().includes(query.value.trim().toLowerCase());
}));
const missing = row => materials(row).some(m => m.qty > available(row.warehouse_id,m.material_id));
const line = () => ({ material_id: "", qty: 1 });
function open() {
  form.value = {
    product_id: "", warehouse_id: 1, qty: 1,
    bom_id: props.db.boms[0]?.id || "", items: [line()],
  };
}
const bom = computed(() => props.db.boms.find(b => b.id === form.value?.bom_id));
const demand = computed(() => {
  const f = form.value;
  if (!f || isBom.value) return [];
  return (bom.value?.items || f.items).filter(i => i.material_id).map(i => ({
    id: i.material_id,
    required: i.qty * (bom.value ? f.qty : 1),
    stock: available(f.warehouse_id, i.material_id),
  }));
});
async function save() {
  const { product_id, qty, warehouse_id, bom_id, items } = form.value;
  const data = isBom.value ? { product_id, items } : bom_id ?
    { bom_id, qty, warehouse_id } :
    { product_id, qty, warehouse_id, material_id: items[0].material_id, material_qty: items[0].qty };
  if (await props.run(props.tab, data)) form.value = null;
}
function change(row, action, label) {
  if (confirm("确定" + label + " " + row.no + "？")) props.run("production/" + row.id + "/" + action, {});
}
</script>

<template>
  <div class="title">
    <h1>{{ title }}</h1><i />
    <button class="primary" @click="open"><Plus />新增{{ title }}</button>
  </div>
  <p v-if="error && !form" class="error">{{ error }}</p>
  <section class="card">
    <h3>
      <Search />
      <input v-model="query" placeholder="搜索编号、商品或原料" />
      <select v-if="!isBom" v-model="status" aria-label="工单状态">
        <option value="">全部状态</option>
        <option v-for="s in ['待生产','生产中','已完工','已取消']" :key="s">{{ s }}</option>
      </select>
      <i /><small>共 {{ rows.length }} 条</small>
    </h3>
    <div class="scroll">
      <table>
        <thead><tr>
          <th>{{ isBom ? '清单编号' : '工单编号' }}</th><th>成品</th>
          <template v-if="!isBom"><th>生产数量</th><th>仓库</th></template>
          <th>{{ isBom ? '单件耗料' : '总耗料' }}</th>
          <template v-if="!isBom"><th>状态</th><th>创建时间</th><th>操作</th></template>
        </tr></thead>
        <tbody>
          <tr v-for="row in rows" :key="row.id">
            <td>{{ isBom ? 'BOM-' + row.id : row.no }}</td>
            <td>{{ product(row.product_id).name }}<small>{{ product(row.product_id).sku }}</small></td>
            <template v-if="!isBom"><td>{{ row.qty }} {{ product(row.product_id).unit }}</td><td>{{ warehouse(row.warehouse_id) }}</td></template>
            <td>
              <div v-for="m in materials(row)" :key="m.material_id" class="material">
                {{ product(m.material_id).name }} × {{ m.qty }} {{ product(m.material_id).unit }}
                <b v-if="row.status === '待生产' && m.qty > available(row.warehouse_id,m.material_id)" class="warn">
                  缺 {{ m.qty - available(row.warehouse_id,m.material_id) }}
                </b>
              </div>
            </td>
            <template v-if="!isBom">
              <td><span class="tag">{{ row.status }}</span></td><td>{{ row.created_at }}</td>
              <td>
                <div class="flex" v-if="row.status === '待生产'">
                  <button :disabled="busy || missing(row)" :title="missing(row)?'可用库存不足，请补料或核对销售预留':undefined" @click="change(row,'start','领料开工')">领料开工</button>
                  <button :disabled="busy" @click="change(row,'cancel','取消')">取消</button>
                </div>
                <button v-else-if="row.status === '生产中'" :disabled="busy" @click="change(row,'finish','完工入库')">完工入库</button>
                <button @click="printDocument('production',row,db)">打印</button>
              </td>
            </template>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="!rows.length">{{ !db[tab].length ? '暂无记录，点击右上角新增' + title : '暂无符合条件的数据' }}</p>
  </section>

  <div v-if="form" class="overlay">
    <form class="card production" @submit.prevent="save">
      <h3>新增{{ title }}<i /><button type="button" aria-label="关闭" @click="form = null"><X /></button></h3>
      <template v-if="!isBom">
        <label>物料清单
          <select v-model="form.bom_id">
            <option value="">手工指定单种原料</option>
            <option v-for="b in db.boms" :key="b.id" :value="b.id">BOM-{{ b.id }} · {{ product(b.product_id).name }} · {{ b.items.length }} 种原料</option>
          </select>
        </label>
        <div class="pair">
          <label>领料及入库仓库
            <select v-model="form.warehouse_id" required>
              <option v-for="w in db.warehouses" :key="w.id" :value="w.id">{{ w.name }}</option>
            </select>
          </label>
          <label>生产数量<input type="number" v-model="form.qty" min="1" required /></label>
        </div>
      </template>
      <label v-if="isBom || !bom">成品
        <select required v-model="form.product_id">
          <option value="" disabled>选择成品</option>
          <option v-for="p in db.products" :key="p.id" :value="p.id">{{ p.name }} · {{ p.sku }}</option>
        </select>
      </label>
      <div v-if="isBom" class="flex"><strong>单件耗料</strong><i />
        <button type="button" :disabled="form.items.length >= 100" @click="form.items.push(line())"><Plus />添加原料</button>
      </div>
      <template v-if="isBom || !bom">
        <div v-for="(m, index) in form.items" :key="index" class="pair">
          <label>原料
            <select required v-model="m.material_id">
              <option disabled value="">选择原料</option>
              <option v-for="p in db.products" :key="p.id" :value="p.id"
                :disabled="p.id === form.product_id || form.items.some(other => other !== m && other.material_id === p.id)">
                {{ p.name }} · {{ p.sku }}
              </option>
            </select>
          </label>
          <label>{{ isBom ? '单件用量' : '总耗料' }} {{ product(m.material_id).unit }}
            <input v-model="m.qty" type="number" min="1" required />
          </label>
          <button v-if="isBom" type="button" aria-label="删除原料" :disabled="form.items.length === 1" @click="form.items.splice(index,1)"><Trash2 /></button>
        </div>
      </template>
      <template v-if="demand.length">
        <h3>领料预览<small>开工扣料不占用销售预留</small></h3>
        <div class="scroll">
          <table>
            <thead><tr><th>原料</th><th>需求量</th><th>可用库存</th><th>备料状态</th></tr></thead>
            <tbody><tr v-for="d in demand" :key="d.id">
              <td>{{ product(d.id).name }}</td><td>{{ d.required }} {{ product(d.id).unit }}</td><td>{{ d.stock }}</td>
              <td><span v-if="d.required > d.stock" class="warn">缺 {{ d.required - d.stock }}</span><em v-else>充足</em></td>
            </tr></tbody>
          </table>
        </div>
      </template>
      <p class="error">{{ error }}</p>
      <button class="primary" :disabled="busy">保存</button>
    </form>
  </div>
</template>

<style scoped>
form.card.production { width: min(680px, 94vw); }
.pair { display: flex; align-items: center; gap: 12px; }
.pair label { min-width: 0; flex: 1; }
.pair label:first-child { flex: 2; }
.pair button { margin-top: 26px; }
td small { display: block; margin-top: 5px; color: #74839c; }
.material { line-height: 1.9; }
h3 { flex-wrap: wrap; }
@media (max-width: 680px) {
  form.card.production { padding: 16px; }
}
</style>
