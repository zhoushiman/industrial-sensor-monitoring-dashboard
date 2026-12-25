#!/usr/bin/env python
# -*- coding: utf-8 -*-
import json
import sys
import os
from multiprocessing import Process
import uvicorn

import routes
import server
from fastapi_server import create_app # 导入FastAPI应用创建函数


class Config(object):
    def __init__(self, server_id, device_ip):
        self.SERVER_ID = server_id
        self.DEVICE_IP = device_ip
        self.SUB_TOPIC = "e/req/" + server_id
        self.PUB_TOPIC = "e/resp/" + server_id


def _parse_env(s):
    if s is None:
        return None
    s = s.strip()
    if not s:
        return None
    if (s[0] == "'" and s[-1] == "'") or (s[0] == '"' and s[-1] == '"'):
        s = s[1:-1]
    try:
        return json.loads(s)
    except Exception:
        return None

def run_fastapi_server():
    """运行FastAPI服务器的函数"""
    print("启动FastAPI服务器...")
    app = create_app()
    uvicorn.run(app, host="0.0.0.0", port=8000)

def run_init_sequence(cfg, env):
    """执行初始化序列的函数"""
    print("执行初始化序列...")
    addr = env.get("isdp.nacos", "http://nacos:8848")
    client = server.init(cfg, addr, "component")
    server.load(client, cfg)
    routes.refresh(cfg)
    server.init_mqtt()
    print("初始化序列完成。")

envStr = sys.argv[1] if len(sys.argv) > 1 else ""
env = _parse_env(envStr) or _parse_env(os.getenv("ISDP_JSON")) or _parse_env(os.getenv("JSON_PARAMS"))
if env is None:
    raise Exception("启动参数解析失败: 无效的 JSON")
if env.get("isdp.instance-id") is None:
    raise Exception("Can't get isdp.instance-id")
cfg = Config(server_id=env.get("isdp.instance-id"), device_ip=env.get("isdp.instance-ip", env.get("isdp.instance-id")))

if __name__ == '__main__':
    # print("project: ", 'admin_large_screen_display')
    # print("启动参数: ", envStr)
    # addr = env.get("isdp.nacos", "http://nacos:8848")
    #
    # client = server.init(cfg, addr, "component")
    #
    # server.load(client, cfg)
    #
    # routes.refresh(cfg)
    #
    # server.init_mqtt()
    #
    print("project: ", 'admin_large_screen_display')
    print("启动参数: ", envStr)

    # 创建并启动两个进程
    fastapi_process = Process(target=run_fastapi_server)
    init_process = Process(target=run_init_sequence, args=(cfg, env))

    # 启动进程
    fastapi_process.start()
    init_process.start()

    try:
        # 等待两个进程完成（FastAPI进程通常是无限运行的）
        fastapi_process.join()
        init_process.join()
    except KeyboardInterrupt:
        print("收到中断信号，终止进程...")
        fastapi_process.terminate()
        init_process.terminate()
        fastapi_process.join()
        init_process.join()
        print("所有进程已终止。")