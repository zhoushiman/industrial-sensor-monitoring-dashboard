# 工业传感器监测大屏

**Industrial Sensor Monitoring Dashboard** · Python 全栈 / 数据采集与可视化

围绕工业现场传感器数据，覆盖 **PLC 寄存器读取 → Modbus-TCP 采集 → MySQL 入库 → FastAPI 查询 → 数据清洗与特征处理 → ECharts 大屏展示** 的项目链路。仓库主体已按原始源码同步，另外保留了一个不依赖 PLC、MySQL、Redis 和 MQTT 的离线演示入口。

> 本仓库是用于代码阅读和作品展示的**公开脱敏整理版**，不是企业上线系统。真实设备地址、账号密码、内部服务配置、缓存、虚拟环境和数据集未上传。离线演示数据是合成的，不代表现场实测。

## 快速预览（已验证可运行）

环境：Python 3.10+，不需要安装第三方包。

```powershell
python demo\demo_server.py
```

打开：<http://127.0.0.1:18080>，按 `Ctrl+C` 停止。

演示服务器使用**原始大屏前端**，只在 HTTP 响应里临时覆盖 `/runtime-config.js`，把原始前端指向同源的合成数据接口，因此仓库中的原始前端文件无需修改。

已验证：

- 浏览器加载原始前端后状态为“数据正常”
- 8 张 ECharts 图表正常渲染
- 浏览器控制台无报错
- 6 项 Modbus 协议相关单元测试通过

## 页面与流程图

![工业传感器监测大屏运行截图](docs/dashboard.jpg)

![工业传感器监测大屏架构流程图](docs/architecture.png)

截图来自项目报告，仅裁去浏览器栏；其中累计量显示为 `--`，不能据此推断全部测点长期稳定。架构图是后整理的说明材料，不属于原始源码。

## 仓库内容

```text
industrial-sensor-monitoring-dashboard/
├─ dashboard/                    # 原始大屏前端（未改代码）
│  ├─ index.html
│  ├─ styles.css
│  ├─ app.js
│  ├─ runtime-config.js          # 原始本地后端配置
│  └─ vendor/echarts.min.js       # 原始 ECharts 5.6.0
├─ backend/                      # 原始大屏工程的后端、启动脚本与说明（脱敏）
│  ├─ fastapi_server.py
│  ├─ routes.py
│  ├─ operations.py              # 原始 MySQL 查询与 Modbus 读取实现
│  ├─ operations-inster.py       # 原工程保留的早期入库实现
│  ├─ server.py / init.py / functions.py / data2operates.py
│  ├─ start_dashboard.py / .bat / .command
│  ├─ Dockerfile
│  ├─ README.original.md         # 原工程使用手册（内网地址已换成文档示例）
│  └─ .env.example               # 本仓库新增的配置示例
├─ services/                     # 相关原始传感器微服务源码（脱敏）
│  ├─ 3223005202_humidity_data/              # 采集、查询、MQTT 振动值整合版
│  ├─ 3223005202_collect_plc/                # PLC 采集服务
│  ├─ 3223005202_db_insert/                  # 数据入库服务
│  ├─ 3223005202_clean_data2/                # 数据清洗
│  ├─ 3223005202_collect_sql_data/           # 从 MySQL 取数
│  ├─ 3223005202_feature_engineer/           # 特征处理
│  ├─ 3223005202_gongye_visualize/           # 折线/柱状/热力等可视化接口
│  ├─ 3223005202_hc_data_Collection/         # HTTP 数据采集
│  ├─ 3223005202_hc_data_write/              # HTTP 数据写入
│  └─ 3223005202_mqtt_data_get/              # MQTT/Modbus-RTU 采集
├─ database/schema.sql           # 原始 sensor_data 建表结构（仅 DDL）
├─ demo/demo_server.py           # 本仓库新增：离线合成数据演示
├─ docs/                         # 架构图、协议帧说明、截图
├─ tests/test_original_modbus.py # 本仓库新增：针对原始 read_register 的测试
├─ requirements.txt              # 原始工程依赖清单
├─ THIRD_PARTY_NOTICES.md
└─ README.md
```

## 与原始源码的对应关系

### 保留原始实现的部分

- **`dashboard/`**：与原工程 `admin_large_screen_display/dashboard/` 的 `index.html`、`styles.css`、`app.js`、`runtime-config.js`、`vendor/echarts.min.js` 五个文件逐字节一致；原始 ECharts 版本为 5.6.0。
- **`backend/`**：由原工程 `admin_large_screen_display/` 同步，`fastapi_server.py`、`routes.py`、`server.py`、`init.py`、`functions.py`、`Dockerfile` 等文件保留原实现。`operations.py` 的查询、数据解析和 `read_register()` 逻辑保留，只把硬编码数据库连接信息改成环境变量。
- **`services/`**：由原始源码归档里的相关传感器微服务复制整理，共 10 个服务；包括 PLC 采集、入库、清洗、特征、可视化及 MQTT/HTTP 采集。
- **`database/schema.sql`**：来自原始 `sensor_data_dev.sql`，只保留 `CREATE TABLE`，删除了所有示例数据、地址及非结构内容。
- **`requirements.txt`**：保留原始依赖清单。

### 为公开与可运行所做的改动

- 真实内网 IP 改为环境变量读取；文档、注释中的示例地址改为 RFC 5737 文档地址。
- 硬编码 MySQL / MQTT 账号密码改为环境变量或空默认值；没有把真实凭据写入仓库。
- 删除 `.git`、`.venv`、`.idea`、`.DS_Store`、`__pycache__`、`nacos-data`、原始数据/图片及报告；这些不属于公开源码。
- `services/3223005202_feature_engineer/operations.py` 原文末尾有多余引号导致语法错误，仅做了最小的引号修复，使全部 Python 文件可编译。
- 原工程启动脚本 `start_dashboard.py` 保留，内网地址样例换成文档地址。

### 本仓库新增、不是原始源码的部分

- `demo/demo_server.py`：标准库 HTTP 演示服务器，合成数据；
- `tests/test_original_modbus.py`：对原始 `read_register()` 的 6 项测试；
- `docs/` 中架构图、协议说明、截图及 `README.md`、`backend/.env.example`、`THIRD_PARTY_NOTICES.md`；
- 离线演示所需的接口地址覆盖：只在 HTTP 响应时注入，不修改原始前端文件。

## 功能与技术点

- **数据采集**：`operations.py` 的 `read_register()` 使用 Modbus-TCP 功能码 `0x03` 读取保持寄存器；相关服务中保留约 5 秒轮询、多个测点采集和 MQTT 振动值获取实现。
- **数据存储**：`sensor_data` 保存传感器类型、采样时间、数值、质量位、单位与描述；`db_insert` 和原始 SQL 脚本对应入库。
- **数据服务**：FastAPI `GET /api/query?sensor=...&time_unit=minute&limit=...`，返回 `categories` 与 `series`；原始 `operations.py` 保留读库、时间标签、数值换算及错误返回逻辑。
- **数据处理**：`services/` 保留清洗、SQL 取数、特征工程、可视化接口；其中包括缺失值/异常值处理与标准化等实现，具体口径以源码为准。
- **数据展示**：原始 ECharts 大屏显示总能耗、环境趋势、温湿度与倾角仪表、倾角历史、设备信息、噪音峰值；默认 30 秒自动刷新，支持“立即刷新”。

## 实机联调与公开仓库可复现范围

根据原始项目记录，作者已在实验硬件环境中完成 **PLC → MySQL → FastAPI → ECharts 大屏**的端到端联调；原始源码与项目报告保留了相应实现和结果。这是原始工程的实绩。

本仓库是把原始源码脱敏、整理后放到公开环境，**没有重新连接你的现场硬件做第二轮实机复测**；下面的硬件后端启动步骤需要原来的一整套外部环境，不能把“离线演示可运行”写成又一轮现场硬件验证。原始硬件后端路径如下：

1. 安装 `requirements.txt` 中的原始依赖；
2. 准备真实的 MySQL（表结构可用 `database/schema.sql`），按需准备 Nacos、Redis、MQTT、MinIO；
3. 参考 `backend/README.original.md` 和 `backend/start_dashboard.py` 启动；数据库/设备/消息服务地址用环境变量配置，禁止提交真实 `.env`；
4. 相关变量包括 `PLC_IP`、`PLC_PORT`、`MYSQL_HOST`、`MYSQL_PORT`、`MYSQL_USER`、`MYSQL_PASSWORD`、`MYSQL_DATABASE`、`MQTT_BROKER`、`MQTT_USERNAME`、`MQTT_PASSWORD` 等。

PLC、MySQL、MQTT、MinIO、Nacos 等外部服务不随仓库分发；相关微服务需要原来的一整套运行环境，不能把离线演示通过等同于全部微服务已联调通过。

## 协议说明与测试

`docs/protocol.md` 记录 Modbus-TCP 功能码 `0x03` 的单寄存器请求帧、正常响应与异常响应。测试直接调用原始 `backend/operations.py` 的 `read_register()`，用内存假 socket 覆盖：

- 请求帧逐字节比较
- 大端数值解析
- 功能码异常响应
- 截断响应
- 连接异常
- 地址越界

```powershell
python -m unittest discover -s tests -v
```

这组测试不代表现场硬件通信性能。公开同步后全仓 75 个 Python 文件已做语法检查，无语法错误。

## 数据与证据说明

- **原始项目实绩（作者在实验硬件环境的记录）**：约 5 秒采集周期、30 秒大屏刷新、Modbus-TCP 读取、MySQL 入库与查询、采集结果在大屏展示；原始源码和报告可对应。
- **本仓库公开环境实际验证**：离线演示浏览器检查、6 项单元测试、全部 Python 文件语法编译；另用内存替身替换 `_get_sensor_history()` 后，原始 FastAPI `/api/query` 路由返回 HTTP 200 和预期数据结构（该替身测试不连接真实数据库）。
- **未独立复核或没有依据的指标**：真实接口平均时延、并发吞吐、可用率、长期稳定性、清洗前后收益等，不写成已取得的结果；公开仓库不冒充实机复测。

## 第三方组件

[Apache ECharts 5.6.0](https://echarts.apache.org/) 使用其自带的 Apache-2.0 许可。仓库不包含原始报告、个人简历、联系方式、数据压缩包或真实设备凭据。
