# 工业传感器监测大屏

**Industrial Sensor Monitoring Dashboard** · Python 全栈 / 数据采集与可视化

围绕工业现场传感器数据，打通 **PLC 寄存器读取 → Modbus-TCP 采集 → MySQL 入库 → FastAPI 查询 → 数据清洗与特征处理 → ECharts 大屏展示** 的完整链路。仓库内置一个不依赖 PLC、MySQL、Redis 和 MQTT 的离线演示入口，克隆后可直接运行。

> 本仓库为公开展示版：代码与课程项目源码同步，真实凭据、内网地址与数据集已脱敏或未上传；演示数据为合成，非现场实测。下文用「原始实机记录」与「公开环境已验证」两类标记区分证据来源。

![工业传感器监测大屏运行截图](docs/dashboard.jpg)

![架构流程图](docs/architecture.png)

截图取自项目报告，仅裁去浏览器栏；架构图为后续整理的说明材料。

## 快速运行（离线演示，零依赖）

环境：Python 3.10+，不需要安装第三方包。

```powershell
python demo\demo_server.py
```

打开 <http://127.0.0.1:18080>，按 `Ctrl+C` 停止。

演示服务器返回**原始大屏前端**的静态文件，仅在响应 `/runtime-config.js` 时由服务器动态生成一份配置，把 API 基址指向同源的 `/demo-api`；`dashboard/` 下的前端文件因此与课程工程原始前端逐字节一致、未作修改。合成数据由 `demo/demo_server.py` 在进程内生成，不写入仓库任何数据文件。

## 主要实现

- **数据采集**：`operations.py` 的 `read_register()` 用 Modbus-TCP 功能码 `0x03` 读取保持寄存器；相关服务保留约 5 秒轮询、多测点采集与 MQTT 振动值获取。
- **数据存储**：`sensor_data` 表保存传感器类型、采样时间、数值、质量位、单位与描述；`db_insert` 与原始 SQL 脚本对应入库。
- **数据服务**：FastAPI `GET /api/query?sensor=...&time_unit=minute&limit=...`，返回 `categories` 与 `series`；实现时间戳游标增量拉取、检查点续传，保留读库、时间标签、数值换算与错误返回逻辑。
- **数据处理**：去重、均值缺失填充、3σ 异常值剔除、Z-score 标准化与低方差特征过滤；`services/` 保留清洗、SQL 取数、特征工程与可视化接口实现。
- **数据展示**：原始 ECharts 大屏展示总能耗、环境趋势、温湿度与倾角仪表、倾角历史、设备信息、噪音峰值；默认 30 秒自动刷新，支持“立即刷新”。
- **测试**：`tests/test_original_modbus.py` 针对原始 `read_register()` 的 6 项测试，覆盖请求帧逐字节比较、大端数值解析、功能码异常响应、截断响应、连接异常、地址越界。

## 证据

**原始实机记录（项目已完成部分）**
项目记录显示，已在实验硬件环境完成 **PLC → MySQL → FastAPI → ECharts 大屏** 的端到端联调：约 5 秒采集周期、30 秒大屏刷新、Modbus-TCP 读取、MySQL 入库与查询、采集结果在大屏展示，源码与项目报告保留了实现和结果。

**公开环境已验证（本次整理后实测）**
- 浏览器加载原始前端后状态显示“数据正常”（演示数据为合成）
- 8 张 ECharts 图表正常渲染，控制台无报错
- 6 项 Modbus 协议单元测试通过
- 全部 Python 文件通过语法解析

**未测项**
接口时延、并发吞吐、可用率、长期稳定性、清洗前后收益。这些指标本仓库没有测量数据。

协议细节见 `docs/protocol.md`，记录 Modbus-TCP `0x03` 的单寄存器请求帧、正常响应与异常响应；测试用内存假 socket 验证报文与解析，不涉及现场硬件通信。

```powershell
python -m unittest discover -s tests -v
```

## 仓库内容

```text
industrial-sensor-monitoring-dashboard/
├─ dashboard/                    # 课程工程原始大屏前端（未改代码）
│  ├─ index.html
│  ├─ styles.css
│  ├─ app.js
│  ├─ runtime-config.js          # 原始本地后端配置
│  └─ vendor/echarts.min.js      # ECharts 5.6.0
├─ backend/                      # 原始后端、启动脚本与说明（脱敏）
│  ├─ fastapi_server.py
│  ├─ routes.py
│  ├─ operations.py              # 原始 MySQL 查询与 Modbus 读取实现
│  ├─ operations-inster.py       # 原工程保留的早期入库实现（文件名沿用原工程）
│  ├─ server.py / init.py / functions.py / data2operates.py
│  ├─ start_dashboard.py / .bat / .command
│  ├─ Dockerfile
│  ├─ README.original.md         # 原工程使用手册（内网地址已换成文档示例）
│  └─ .env.example               # 本仓库新增的配置示例
├─ services/                     # 相关原始传感器微服务源码（脱敏）
│  ├─ humidity_data/              # 采集、查询、MQTT 振动值整合版
│  ├─ collect_plc/                # PLC 采集服务
│  ├─ db_insert/                  # 数据入库服务
│  ├─ clean_data2/                # 数据清洗
│  ├─ collect_sql_data/           # 从 MySQL 取数
│  ├─ feature_engineer/           # 特征处理
│  ├─ gongye_visualize/           # 折线/柱状/热力等可视化接口
│  ├─ hc_data_Collection/         # HTTP 数据采集
│  ├─ hc_data_write/              # HTTP 数据写入
│  └─ mqtt_data_get/              # MQTT/Modbus-RTU 采集
├─ database/schema.sql           # 原始 sensor_data 建表结构（仅 DDL）
├─ demo/demo_server.py           # 本仓库新增：离线合成数据演示
├─ docs/                         # 架构图、协议帧说明、截图
├─ tests/test_original_modbus.py # 本仓库新增：针对原始 read_register 的测试
├─ requirements.txt              # 原始工程依赖清单
├─ THIRD_PARTY_NOTICES.md
└─ README.md
```

**代码来源说明**：`dashboard/` 的五个文件与课程工程原始前端逐字节一致；`backend/` 与 `services/` 由原工程同步，仅把硬编码的连接信息改为环境变量（`operations.py` 的查询、解析与 `read_register()` 逻辑保留原实现）；`database/schema.sql` 只保留 `CREATE TABLE`，删除了示例数据；`demo/`、`tests/`、`docs/`、`README.md`、`backend/.env.example`、`THIRD_PARTY_NOTICES.md` 为本仓库新增。真实设备地址、账号密码、内部服务配置、缓存、虚拟环境、数据集与报告未上传；文档中的示例地址统一使用 RFC 5737 文档地址。

## 复现真实硬件链路

上述步骤需要原来一整套外部环境，不随仓库分发：

1. 安装 `requirements.txt` 中的原始依赖；
2. 准备 MySQL（表结构用 `database/schema.sql`），按需准备 Nacos、Redis、MQTT、MinIO；
3. 参考 `backend/README.original.md` 与 `backend/start_dashboard.py` 启动，连接信息用环境变量配置。

```
PLC_IP / PLC_PORT
MYSQL_HOST / MYSQL_PORT / MYSQL_USER / MYSQL_PASSWORD / MYSQL_DATABASE
MQTT_BROKER / MQTT_USERNAME / MQTT_PASSWORD
```

离线演示覆盖前端与合成数据接口，不覆盖上述微服务；真实凭据只应放在本地 `.env`，不要提交。

## 后续可做

- 把 6 项协议单测扩到采集—入库—查询的端到端用例，用容器化的 MySQL 跑通；
- 前端从 30 秒轮询改为 WebSocket 推送，减少无效查询；
- 补一层测点健康度检查（断传、漂移、长期偏置），把清洗规则从脚本固化进服务。

## 第三方组件

[Apache ECharts 5.6.0](https://echarts.apache.org/) 使用其自带的 Apache-2.0 许可。仓库不包含原始报告、个人简历、联系方式、数据压缩包或真实设备凭据。

---

作者：周诗漫 · 2026
