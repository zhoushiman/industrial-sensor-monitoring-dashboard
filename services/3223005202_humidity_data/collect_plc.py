#!/usr/bin/env python
# -*- coding: utf-8 -*-
import datetime
import time
import socket

# 导入工具函数
from plc_utils import (
    read_register,
    insert_sensor_data,
    scale_plc_value,
    DEFAULT_PLC_IP,
    DEFAULT_PLC_PORT,
)

# ===== 传感器地址映射=====
SENSOR_ADDRESS_MAP = [
    ("电压 (0.1V)", 2000, "voltage"),
    ("温度值 (0.1°C)", 2021, "temperature"),
    ("湿度值 (0.1°C)", 2020, "humidity"),
    ("噪音值 (dB)", 2030, "noise_level"),
    ("X轴倾斜角度", 2050, "x_axis_tilt_angle"),
    ("Y轴倾斜角度", 2051, "y_axis_tilt_angle"),
    ("Z轴倾斜角度", 2052, "z_axis_tilt_angle"),
]

COLLECT_INTERVAL = 5  # 采集间隔（秒）

def connect_plc(ip, port):
    """建立 TCP 连接（直接使用 socket，不依赖原文件中的其他函数）"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        sock.connect((ip, port))
        print(f"✅ 已连接 PLC {ip}:{port}")
        return sock
    except Exception as e:
        print(f"❌ 连接 PLC 失败: {e}")
        return None

def collect_once(sock, plc_ip):
    """执行一次完整采集"""
    now = datetime.datetime.now()
    for desc, addr, sensor_id in SENSOR_ADDRESS_MAP:
        value = read_register(sock, addr) 
        actual_value = scale_plc_value(value, sensor_id)
        if value is not None:
            insert_sensor_data(
                sensor_id=sensor_id,
                ts=now,
                value=actual_value,
                quality=1,
                unit="1",
                extra=desc,
                machine=0,
                ip_address=plc_ip
            )
            print(f"[{now}] {desc} (地址 {addr}) = {actual_value}")
        else:
            print(f"[{now}] {desc} (地址 {addr}) 读取失败")
    print("本轮采集完成\n")

def main():
    plc_ip = DEFAULT_PLC_IP   
    plc_port = DEFAULT_PLC_PORT

    print("🔄 连接 PLC ...")
    sock = connect_plc(plc_ip, plc_port)
    if sock is None:
        print("无法连接 PLC，程序退出")
        return

    print("🚀 开始循环采集，按 Ctrl+C 停止")
    try:
        while True:
            collect_once(sock, plc_ip)
            time.sleep(COLLECT_INTERVAL)
    except KeyboardInterrupt:
        print("\n⏹ 用户中断，正在退出...")
    finally:
        sock.close()
        print("✅ PLC 连接已关闭")

if __name__ == "__main__":
    main()
