# 工业传感器监测大屏

**Industrial Sensor Monitoring Dashboard** · Python 全栈 / 数据采集与可视化

围绕工业现场传感器数据，构建从 **PLC 寄存器读取 → Modbus-TCP 采集 → MySQL 入库 → FastAPI 查询 → ECharts 大屏展示** 的完整数据采集与可视化链路，并整理了增量采集、断点续传与数据质量处理能力。

> 本仓库是项目整合后的**公开整理版**，用于代码阅读和作品展示，不是企业上线系统。`dashboard/` 中的 `index.html`、`styles.css`、`app.js`、`runtime-config.js` 和 ECharts 5.6.0 已与原始项目的前端目录同步，保留原实现；为方便直接预览，另提供不依赖硬件和 MySQL 的离线演示服务器。演示数据为合成数据，不代表现场实测。

## 项目预览

### 架构流程图

![工业传感器监测大屏架构流程图](docs/architecture.png)

### 原始运行截图

![工业传感器监测大屏运行截图](docs/dashboard.jpg)

> 原始截图来自项目报告，仅裁去浏览器标签栏。图中部分累计量显示为 `--`；它用于展示页面布局、已有数据展示与前后端联调状态，不作为全部测点长期稳定的证明。

## 功能与技术点

- **数据采集**：Python socket 构造 Modbus-TCP 请求帧，读取 PLC 寄存器并解析响应值；报告中的循环采集约每 5 秒执行一轮。
- **数据存储**：MySQL `sensor_data` 表保存传感器标识、时间、数值、质量位、单位和描述等字段。
- **查询接口**：FastAPI `GET /api/query`，接收 `sensor`、`time_unit`、`limit`，返回统一 JSON，包含时间标签与数值序列。
- **数据展示**：ECharts 大屏展示总能耗、环境趋势、五路实时仪表、倾角历史、设备信息和噪音峰值等模块；默认 30 秒自动刷新，支持“立即刷新”。
- **增量处理与数据质量**：组件化项目部分采用时间戳游标和检查点实现增量拉取、断点续传；清洗流程包含去重、均值填充缺失值、3σ 异常剔除、Z-score 标准化和低方差特征过滤。

说明：本仓库的前端脚本与后端查询代码是可脱离现场硬件运行的部分；PLC 采集循环、MySQL 实例和完整增量处理代码需要原始实验环境，不在离线演示中运行。

## 快速预览：不需要 PLC / MySQL

环境：Python 3.10+，不需要安装第三方包。

```powershell
python demo\demo_server.py
```

浏览器打开：<http://127.0.0.1:18080>

演示服务器会：

- 提供 `dashboard/` 下的静态大屏；
- 用**合成数据**响应 `/api/query`；
- 仅在离线预览时由服务器覆盖 `/runtime-config.js`，把原始前端指向同源演示接口；仓库中的原始前端文件没有为此改代码；
- 保持与原前端一致的 JSON 结构，便于检查 ECharts 真实渲染效果。

停止服务：在终端按 `Ctrl+C`。

离线演示的数据是生成的，只用于验证界面和接口形状，不是你的真实设备数据。

## 仓库结构

```text
industrial-sensor-monitoring-dashboard/
├─ dashboard/
│  ├─ index.html           # 大屏页面结构
│  ├─ styles.css           # 深色三栏大屏样式
│  ├─ app.js               # 数据请求、ECharts 配置、刷新逻辑
│  ├─ runtime-config.js    # 原始本地后端配置（演示时由 demo_server.py 动态覆盖）
│  └─ vendor/echarts.min.js# ECharts 5.6.0 本地资源
├─ backend/
│  ├─ fastapi_server.py    # FastAPI 查询服务入口
│  ├─ routes.py            # 路由到 operations.query
│  ├─ operations.py        # Modbus 读取、MySQL 查询（已脱敏为环境变量）
│  └─ .env.example         # 配置示例，不含真实凭据
├─ database/schema.sql     # sensor_data 建表脚本（已移除示例行与设备地址）
├─ demo/demo_server.py     # 无硬件可运行的合成数据演示服务器
├─ docs/
│  ├─ architecture.png     # 五层架构流程图
│  ├─ dashboard.jpg        # 原始运行截图
│  ├─ demo-desktop.png     # 原始前端的离线演示截图
│  └─ protocol.md          # Modbus-TCP 请求/响应帧说明
├─ tests/test_modbus_protocol.py # 协议帧单元测试
├─ requirements.txt
└─ README.md
```

## 接口示例

```http
GET /api/query?sensor=temperature&time_unit=minute&limit=3
```

离线演示返回结构：

```json
{
  "code": 200,
  "msg": "success",
  "data": {
    "categories": ["2026-01-01 10:00:00", "..."],
    "series": [{"name": "温度监测", "data": [31.2, 31.8, 32.2], "unit": "°C"}]
  }
}
```

接入真实后端时，主要入口为 `backend/fastapi_server.py`，依赖安装参考 `requirements.txt`。现场 PLC 与 MySQL 的地址、账号、密码必须通过环境变量提供：

```text
PLC_IP / PLC_PORT
MYSQL_HOST / MYSQL_PORT / MYSQL_USER / MYSQL_PASSWORD / MYSQL_DATABASE
```

## 公开整理时做了什么

- 移除原始硬编码的设备 IP、数据库账号密码与 MQTT 配置；
- 数据库脚本只保留 `CREATE TABLE` 结构，移除了带地址的示例数据；
- 补充了无硬件演示服务器与独立 README；
- 找到并同步原始前端目录的五个文件，保留原始 HTML/CSS/JS 与 ECharts；离线预览的接口地址由演示服务器在响应时覆盖；
- 没有把原始界面资源或已有成果宣称为完全从零独立开发。

## 协议说明与小测试

`docs/protocol.md` 记录了功能码 `0x03` 读取单个保持寄存器的 MBAP 报文、正常响应与异常响应示例；`backend/modbus_tcp.py` 把请求构造与响应解析抽成了仅依赖标准库的纯函数，`backend/operations.py` 的 `read_register()` 使用这两个辅助函数。

```powershell
python -m unittest discover -s tests -v
```

这组测试不需要 PLC 或 MySQL，只验证字节帧构造与解析，不代表现场硬件通信性能。

## 数据与证据说明

- **原始报告记录**：采集循环约 5 秒/次、大屏默认 30 秒刷新、FastAPI 查询与大屏联调。
- **本次整理新增**：离线演示数据、演示服务器、README 与重构的页面样式。
- **未提供量化依据的指标**：接口平均时延、并发吞吐、清洗前后可用率、长期稳定性等，本仓库不写成已取得的结果。

## 来源与第三方组件

- 大屏前端为原始项目 `dashboard/` 目录中的完整文件，HTML、CSS、JS 与 ECharts 未改动；离线演示所需的接口地址由 `demo/demo_server.py` 动态注入；
- [Apache ECharts 5.6.0](https://echarts.apache.org/) 使用其自带的 Apache-2.0 许可；
- 本仓库用于学习记录和求职作品展示，不包含原始项目报告、个人简历、联系方式和原始数据压缩包。
