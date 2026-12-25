# 使用手册

## 注意事项

开发完之后，装个插件，运行

```bash 
pip install pipreqs -i https://pypi.tuna.tsinghua.edu.cn/simple
```

在工程路径内运行命令

```bash
pipreqs ./ --force --pypi-server http://mirrors.aliyun.com/pypi/simple
```

相比 `pip freeze>requirements.txt` 这种方式生成python所需库列表文件，该命令只生成项目所需库依赖，但是偶尔会出现重复的依赖，麻烦检查

如果用到cv2请用带_headless版本：比如 opencv_python_headless==4.7.0.72

本地手动启动方式：

```bash
python3 -u init.py '{"isdp.instance-id":"工程名-1","idsp.nacos":"nacos地址"}'
```

## 前端大屏启动

项目新增了一个独立的前端大屏，目录在 `dashboard/`，使用本地 `ECharts` 资源，不依赖 Node.js。

### 环境要求

- Python 3.9 及以上
- 后端接口遵循 `/api/query` 约定

### 启动方式

macOS：

```bash
python3 start_dashboard.py
```

或双击 `start_dashboard.command`

Windows：

```bat
py -3 start_dashboard.py
```

或双击 `start_dashboard.bat`

启动后会提示输入：

- 后端基础地址，例如 `http://192.0.2.10:8000`
- 本地前端端口，默认 `18080`
- 自动刷新秒数，默认 `30`

### 访问地址

启动成功后，浏览器访问：

```text
http://你的本机IPv4地址:18080
```

例如：

```text
http://192.0.2.11:18080
```

说明：

- 前端默认监听 `0.0.0.0`，允许本机 IPv4 和局域网其他机器访问
- `0.0.0.0` 是监听地址，不是浏览器里直接访问的地址
- 如果局域网其他机器仍无法访问，通常是 Windows 防火墙未放行对应端口

### 代理说明

启动脚本会把前端静态资源服务起来，并把前端发往 `/api/*` 的请求代理到你输入的后端基础地址。这样前端始终走同源地址，避免浏览器直接跨域访问后端时的限制。

如果后续你改成其他方式部署前端，也建议保留同源代理，或者由后端显式开启 CORS。
