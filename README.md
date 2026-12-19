# 云仓 ERP

云仓 ERP 将采购、生产、销售和多仓库存串联起来，支持订单审批、扫码收发、退货对账、经营分析和员工考勤薪资管理。前端使用 Vue 3 和 Vite，后端使用 FastAPI 和 SQLite。Docker Compose 分别启动 Nginx 和 API 服务，数据库持久化到宿主机。

## 用 Docker Compose 部署

准备 Git 和支持 `--wait` 的 Docker Compose v2 或更高版本。Windows 使用 Docker Desktop 的 Linux 容器模式。只用容器运行时，无需另装 Python 或 Node.js。

### 1. 获取源代码

```sh
git clone https://github.com/zjb312/yuncang-ERP.git
cd yuncang-ERP
docker version
docker compose version
```

### 2. 配置并启动

在项目根目录新建 `.env`，写入 `ERP_PASSWORD=你的管理员密码`，将示例值替换为自己的密码。该文件不提交到仓库。未配置时账号和密码均为 `admin`，仅适合本机体验。

```sh
docker compose up -d --build --wait
docker compose ps
```

确认 api 健康且 web 正在运行后，在部署电脑的浏览器地址栏输入 `127.0.0.1:8080`，使用 `admin` 和配置的密码登录。默认只监听本机，仓库不提供在线演示服务。空库首次启动会生成示例数据。系统尚未通过等保三级测评，请勿直接暴露到公网。

### 3. 日常运维

| 操作 | 在项目根目录执行 |
| --- | --- |
| 查看最近日志 | `docker compose logs --tail 100 api web` |
| 停止并移除容器，保留业务数据 | `docker compose down` |
| 重新启动 | `docker compose up -d --wait` |
| 拉取代码并重新构建 | 备份后执行 `git pull --ff-only`，再执行 `docker compose up -d --build --wait` |

**备份与恢复**　先用 `docker compose down` 停止服务，将整个 `backend/data` 目录复制到仓库以外的位置，并记录当前 `git rev-parse HEAD`。恢复时先停服、另存现有目录，再使用与备份匹配的代码和数据目录重新构建。数据库文件为 `backend/data/erp.db`，不要与本机预览进程同时写入。

**常见问题**　端口冲突时把 `compose.yaml` 中的 `127.0.0.1:8080:80` 改为 `127.0.0.1:8081:80`，重新启动并使用新端口。基础镜像默认从 DaoCloud 获取，下载失败时可在 `.env` 另起一行设置 `REGISTRY=docker.io/library` 再重新构建。Python 和 npm 依赖分别使用阿里云和 npmmirror。

## 首次使用与权限

以管理员登录后，可在「账号权限」创建员工账号、调整角色、重置密码或停用账号。更改员工账号后，原登录会话失效。人员档案与登录账号分别维护。系统提供五种固定角色。

| 角色 | 范围 |
| --- | --- |
| 管理员 | 全部模块、账号维护和审批设置 |
| 业务主管 | 业务管理、财务、经营分析、审批、审计与 Excel |
| 业务员 | 采购、销售、生产、仓储及往来单位 |
| 财务 | 应收应付、收付款、退款与经营分析 |
| 人事 | 员工、月度考勤与工资单 |

**订单审批**　新建采购单和销售单默认进入审批中心。业务主管不能审核自己提交的单据。管理员可以自审，也可切换后续新订单是否需要审批。已驳回的订单不能发货或入库，可取消后重新建单。操作审计展示最近 500 条记录，支持按账号和操作内容搜索。

**扫码收发**　在「扫码出入库」选择仓库和方向，用键盘式扫码枪扫描商品编码或绑定的条码，扫码枪结束符设为回车。也可手动输入编码后按回车。重复扫码合并数量，每批最多 100 种商品，核对后一次入账。此功能独立调整库存，已有销售或采购订单请通过原单履约，避免重复出入库。

**月度薪资**　在人事管理录入员工，设置月基本工资和每小时加班费，再登记当月应出勤、实出勤、请假和加班。工资按基本工资乘以实出勤占比、加上加班费和奖金、减去手工扣减计算。请假不计入实出勤，税费等由操作者填写。待确认工资单可撤回重算，确认后锁定。发放只记录状态，不执行转账。

## PC 端预览

工作台汇总待发货、待入库、生产进度和低库存商品。点击下方图片可查看原图。

![工作台与库存预警](docs/screenshots/dashboard.png)

| 销售订单 | 生产工单 |
| --- | --- |
| [![销售订单与发货状态](docs/screenshots/sales.png)](docs/screenshots/sales.png) | [![生产工单与领料进度](docs/screenshots/production.png)](docs/screenshots/production.png) |
| **商品库存** | **库存流水** |
| [![库存数量和安全库存](docs/screenshots/inventory.png)](docs/screenshots/inventory.png) | [![出入库原因与结存](docs/screenshots/movements.png)](docs/screenshots/movements.png) |

### 经营分析与业务管理

经营分析可按日期和仓库筛选，下载月度 CSV。销售与采购按已履约订单的下单日期归集并扣除截至当前的退货，收付款按登记日期统计。收付净额只反映客户和供应商往来，不代表利润。

![经营分析和月度明细](docs/screenshots/reports.png)

| 订单审批 | 扫码出入库 |
| --- | --- |
| [![审核销售和采购订单](docs/screenshots/approvals.png)](docs/screenshots/approvals.png) | [![扫描商品与条码标签](docs/screenshots/scan.png)](docs/screenshots/scan.png) |
| **账号权限** | **操作审计** |
| [![用户与角色](docs/screenshots/users.png)](docs/screenshots/users.png) | [![操作日志](docs/screenshots/audit.png)](docs/screenshots/audit.png) |
| **考勤管理** | **薪资管理** |
| [![月度出勤统计](docs/screenshots/attendance.png)](docs/screenshots/attendance.png) | [![工资确认与发放](docs/screenshots/payroll.png)](docs/screenshots/payroll.png) |

### 盘点、退货与财务

| 库存盘点 | 财务管理 |
| --- | --- |
| [![账面与实盘差异](docs/screenshots/counts.png)](docs/screenshots/counts.png) | [![应收应付与退款](docs/screenshots/finance.png)](docs/screenshots/finance.png) |
| **销售退货** | **采购退货** |
| [![客户退货](docs/screenshots/returns.png)](docs/screenshots/returns.png) | [![供应商退货](docs/screenshots/purchase-returns.png)](docs/screenshots/purchase-returns.png) |
| **打印预览** | **Excel 导入导出** |
| [![A4 单据](docs/screenshots/print.png)](docs/screenshots/print.png) | [![导入校验和报表](docs/screenshots/excel.png)](docs/screenshots/excel.png) |

- 盘点时按仓库和商品输入实盘数量。保存即调整库存。账面数量已变化时需刷新重盘。
- 从已发货销售单或已入库采购单选择商品，可分次退货。销售退货回原仓，采购退货从原仓扣减。
- 财务管理按已履约单据登记收付款。退货超过未结金额时显示待退款。首次引入财务模块之前的历史收付款需按实际情况补录。系统仅登记流水，不发起银行转账。
- 从单据列表打开打印预览，在浏览器中打印或另存 PDF。
- 下载 Excel 模板后可批量新增商品和期初库存。每批最多 1,000 行、2 MB，须先校验再确认。支持导出库存、订单明细和财务对账表。

### 多仓库与生产

| 仓库管理 | 仓库调拨 |
| --- | --- |
| [![仓库列表](docs/screenshots/warehouses.png)](docs/screenshots/warehouses.png) | [![仓库调拨明细](docs/screenshots/transfers.png)](docs/screenshots/transfers.png) |

物料清单（BOM）记录每件成品需要的原料数量。开工前可按工单数量查看用料需求和所选仓库的库存。

| 物料清单 | 工单领料预览 |
| --- | --- |
| [![物料清单与单件耗用量](docs/screenshots/bom.png)](docs/screenshots/bom.png) | [![生产需求与缺料提醒](docs/screenshots/demand.png)](docs/screenshots/demand.png) |

### 多商品订单

销售和采购均可在同一张单据上添加多种商品。系统实时计算每行小计和整单合计。发货时若任一商品库存不足，整张单据保持待发货，所有商品库存不变。

![新增销售订单与明细合计](docs/screenshots/order.png)

<details>
<summary>如何更新截图</summary>

在项目根目录用 Docker Compose 构建镜像后执行以下命令。脚本在独立容器里生成演示数据，用桌面浏览器按 1440 × 960 视口截图，完成后移除演示容器。Windows 使用 Edge，其他平台请先安装 Playwright Chromium。

```powershell
docker compose -p yuncangerp build
npm install --prefix scripts --no-save --package-lock=false playwright
node scripts/screenshots.cjs
```

</details>

## 从旧版本升级

升级前停止服务并备份数据库。首次升级到多账号模式后需重新登录，历史订单默认已批准。从单仓版本首次升级时，原库存和历史单据归入默认仓库。已有分仓记录会保留。商品总库存按全部仓库汇总，流水结存按发生仓库记录。调拨提交后立即生效。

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

## 业务流程示例

1. 创建商品分类和仓库，在商品库存录入原料和成品，建立供应商和客户资料。
2. 在主仓新建采购单，经审批后确认入库。将原料调拨到生产仓，核对两个仓库一出一入，总库存保持不变。
3. 例如，每件成品使用 2 份原料 A 和 1 份原料 B。按物料清单在生产仓开 3 件工单，领料时扣减 6 份 A 和 3 份 B。任一原料短缺时，整单不扣库存。完工后生产仓增加 3 件成品。
4. 选择生产仓新建销售订单，审批后确认发货后查看库存流水与结存。缺货时系统拒绝扣减。未执行的订单可取消。
5. 在人事管理登记员工、部门、岗位和联系方式。

当前支持多用户、多仓，每张销售单或采购单可录入 1–100 种不同商品，生产工单可手工指定单种原料或按 BOM 使用多种原料。数量为整数，创建订单不会预占库存。审批为单级，财务模块不含总账核算。工作台的出入库图表合计不同计量单位的数量，仅供查看活动趋势。
