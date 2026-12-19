# 云仓 ERP v1.1

个人本地试用版。Vue 3 + Vite 前端，FastAPI + SQLite 后端。首次启动自动添加演示数据。只在本机访问 http://127.0.0.1:8080 ，默认账号和密码均为 admin。可在项目根目录 .env 文件中设置 ERP_PASSWORD 以修改容器密码。请勿将演示版暴露到公网，当前未做等保三级测评。

## PC 端预览

工作台汇总待发货、待入库、生产进度和低库存商品。点击下方图片可查看原图。

![工作台与库存预警](docs/screenshots/dashboard.png)

| 销售订单 | 生产工单 |
| --- | --- |
| [![销售订单与发货状态](docs/screenshots/sales.png)](docs/screenshots/sales.png) | [![生产工单与领料进度](docs/screenshots/production.png)](docs/screenshots/production.png) |
| **商品库存** | **库存流水** |
| [![库存数量和安全库存](docs/screenshots/inventory.png)](docs/screenshots/inventory.png) | [![出入库原因与结存](docs/screenshots/movements.png)](docs/screenshots/movements.png) |

### 多商品订单

销售和采购均可在同一张单据上添加多种商品。系统实时计算每行小计和整单合计。发货时若任一商品库存不足，整张单据保持待发货，所有商品库存不变。

![新增销售订单与明细合计](docs/screenshots/order.png)

<details>
<summary>如何更新截图</summary>

在项目根目录用 Docker Compose 构建镜像后执行以下命令。脚本在独立容器里生成演示数据，用桌面浏览器按 1440 × 960 视口截图，完成后移除演示容器。Windows 使用 Edge，其他平台请先安装 Playwright Chromium。

```powershell
docker compose build
npm install --prefix scripts --no-save --package-lock=false playwright
node scripts/screenshots.cjs
```

</details>

## 用 Docker Desktop 启动

在 Windows 上启动 Docker Desktop 的 Linux 容器引擎，在项目根目录执行以下命令。脚本会优先导入本地准备的镜像（如有），构建完成后切换本项目预览进程到容器。

```powershell
.\start-docker.ps1
```

也可直接执行 `docker compose up -d --build --wait`，停止用 `docker compose down`。默认从 DaoCloud 拉取基础镜像，Python 和 npm 依赖分别使用阿里云和 npmmirror。若基础镜像源不可用，在 .env 设置 REGISTRY=docker.io/library 后重新构建。

数据库保存在 backend/data/erp.db，预览与容器共用，停止服务后可复制整个 data 目录备份。不要同时启动两种模式。

## 本机开发

使用 Python 3.13 和 Node.js 22。在项目根目录运行以下命令。

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -r backend/requirements-dev.txt -i https://mirrors.aliyun.com/pypi/simple/
npm --prefix frontend ci --registry=https://registry.npmmirror.com
npm --prefix frontend run build
backend/.venv/Scripts/python preview.py
```

前后端分开调试时，在 backend 目录运行 `.venv/Scripts/python -m uvicorn main:app --reload`，在 frontend 目录运行 `npm run dev`。Vite 将 /api 转发至本机 8000 端口。后端测试在 backend 目录执行 `.venv/Scripts/python -m unittest -v`。

## 试用流程

1. 在商品库存录入原料和成品，建立供应商和客户资料。
2. 新建采购订单，确认入库，查看原料库存增加。
3. 新建生产工单，填写成品数量和总耗料。领料开工扣减原料，完工入库增加成品。
4. 新建销售订单，确认发货后查看库存流水与结存。缺货时系统拒绝扣减。未执行的订单可取消。
5. 在人事管理登记员工、部门、岗位和联系方式。

当前支持单用户、单仓，每张销售单或采购单可录入 1–100 种不同商品，每张生产工单使用一种原料。数量为整数，创建订单不会预占库存。暂不含工资、考勤、财务核算或多级审批。工作台的出入库图表合计不同计量单位的数量，仅供查看活动趋势。
