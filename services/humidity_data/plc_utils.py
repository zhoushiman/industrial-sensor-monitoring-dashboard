#!/usr/bin/env python
# -*- coding: utf-8 -*-
import datetime
import json
import os
import socket
import struct
import sys
import threading
import time

import pymysql
import paho.mqtt.client as mqtt
DEFAULT_PLC_IP = os.getenv("PLC_IP", "127.0.0.1")
DEFAULT_PLC_PORT = 502

DEFAULT_MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
DEFAULT_MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
DEFAULT_MYSQL_USER = os.getenv("MYSQL_USER", "monitor")
DEFAULT_MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
DEFAULT_MYSQL_DB = os.getenv("MYSQL_DATABASE", "sensor_data_dev")

MQTT_BROKER_ADDRESS = os.getenv("MQTT_BROKER", "")
MQTT_BROKER_PORT = int(os.getenv("MQTT_BROKER_PORT", "1883"))
MQTT_USERNAME = os.getenv("MQTT_USERNAME", "")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD", "")
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "")
# plc_utils.py 末尾添加

def scale_plc_value(raw_value, sensor_id):
    """
    根据传感器ID对原始值进行单位换算。
    """
    scaling = {
        "temperature": 0.1,
        "humidity": 0.1,           # 注意：描述中湿度值写的是0.1°C，但实际湿度单位是%，可能描述有误，但按描述处理
        "voltage": 0.1,
        "current": 0.01,
        "frequency": 0.01,
        "power_factor": 0.001,
        "total_active_energy": 0.01,
        "total_water_usage": 0.01,
        "x_axis_tilt_angle": 0.01,
        "y_axis_tilt_angle": 0.01,
        "z_axis_tilt_angle": 0.01,
        "length": 0.1,
        "ph": 1.0,                 # 无缩放
        "illuminance": 1.0,
        "noise_level": 1.0,
        "smoke_status": 1.0,
        "safety_light_curtain": 1.0,
        # 其他根据需要添加
    }
    factor = scaling.get(sensor_id, 1.0)
    return raw_value * factor

def _fetch_latest_mqtt_message(timeout=10.0):
    message_holder = {}
    message_event = threading.Event()

    def on_connect(client, userdata, flags, rc):
        message_holder["connect_rc"] = rc
        if rc == 0:
            result, mid = client.subscribe(MQTT_TOPIC)
            print("mqtt on_connect rc=0, subscribe result:", result, "mid:", mid)
        else:
            print("mqtt on_connect failed rc:", rc)
            message_event.set()

    def on_message(client, userdata, msg):
        print("mqtt on_message topic:", msg.topic, "qos:", msg.qos, "retain:", msg.retain)
        message_holder["payload"] = msg.payload.decode(errors="ignore").strip()
        message_event.set()

    client = None
    try:
        client_id = f"gateway_listener_{int(time.time())}"
        print("mqtt connect start client_id:", client_id, "topic:", MQTT_TOPIC)
        client = mqtt.Client(client_id=client_id)
        client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
        client.on_connect = on_connect
        client.on_message = on_message
        client.connect(MQTT_BROKER_ADDRESS, MQTT_BROKER_PORT, 60)
        client.loop_start()
        print("mqtt waiting for message, timeout:", timeout)
        start_time = time.time()
        message_event.wait(timeout)
        print("mqtt wait done, elapsed:", round(time.time() - start_time, 3))
    except Exception:
        print("mqtt exception in fetch")
        return None
    finally:
        if client is not None:
            try:
                client.loop_stop()
            except Exception:
                pass
            try:
                client.disconnect()
            except Exception:
                pass

    payload = message_holder.get("payload")
    if not payload:
        print("mqtt payload empty, connect_rc:", message_holder.get("connect_rc"))
        return None
    try:
        message = json.loads(payload)
    except json.JSONDecodeError:
        print("mqtt json decode error, payload:", payload)
        return None
    return {
        "data": message,
        "timestamp": time.time(),
        "raw": payload,
    }


def _extract_vibration_value(message):
    if isinstance(message, dict):
        az_value = message.get("az")
        if isinstance(az_value, (int, float)):
            return az_value
        nested = message.get("data")
        if isinstance(nested, dict):
            az_value = nested.get("az")
            if isinstance(az_value, (int, float)):
                return az_value
    return None


def _insert_vibration_from_mqtt(quality=0, unit=None, machine=None, timeout=10.0):
    message_snapshot = _fetch_latest_mqtt_message(timeout=timeout)
    if not message_snapshot:
        print("message_snapshot为none")
        return None
    value = _extract_vibration_value(message_snapshot.get("data"))
    if value is None:
        print("value为none")
        return None
    insert_sensor_data(
        sensor_id="vibration",
        ts=datetime.datetime.now(),
        value=value,
        quality=quality,
        unit=unit,
        extra="vibration",
        machine=machine,
        ip_address=MQTT_BROKER_ADDRESS,
    )
    return value


def _get_mysql_config():
    cfg = {}
    try:
        import server
        if server.config:
            cfg = server.config.get("MYSQL") or {}
    except Exception:
        cfg = {}

    return {
        "HOST": cfg.get("HOST") or os.getenv("MYSQL_HOST") or DEFAULT_MYSQL_HOST,
        "PORT": int(cfg.get("PORT") or os.getenv("MYSQL_PORT") or DEFAULT_MYSQL_PORT),
        "USER": cfg.get("USER") or os.getenv("MYSQL_USER") or DEFAULT_MYSQL_USER,
        "PASSWORD": cfg.get("PASSWORD") or os.getenv("MYSQL_PASSWORD") or DEFAULT_MYSQL_PASSWORD,
        "DB": cfg.get("DB") or os.getenv("MYSQL_DATABASE") or DEFAULT_MYSQL_DB,
    }


def _get_mysql_conn():
    cfg = _get_mysql_config()
    missing = [key for key in ("HOST", "USER", "PASSWORD", "DB") if not cfg.get(key)]
    if missing:
        raise ValueError("MySQL config missing: " + ", ".join(missing))

    return pymysql.connect(
        host=cfg["HOST"],
        port=cfg["PORT"],
        user=cfg["USER"],
        password=cfg["PASSWORD"],
        database=cfg["DB"],
        charset="utf8mb4",
        autocommit=True,
    )


def insert_sensor_data(
    sensor_id,
    ts,
    value,
    quality=0,
    unit=None,
    extra=None,
    machine=None,
    ip_address=None,
):
    if extra is None:
        extra_payload = None
    elif isinstance(extra, str):
        extra_payload = extra
    else:
        extra_payload = json.dumps(extra, ensure_ascii=False)
    sql = (
        "INSERT INTO sensor_data "
        "(sensor_id, ts, value, quality, unit, extra, machine, ip_address) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
    )
    conn = _get_mysql_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                sql,
                (sensor_id, ts, value, quality, unit, extra_payload, machine, ip_address),
            )
    finally:
        conn.close()

# 读内存地址方法
def read_register(client, address):
    """
    读取单个寄存器
    """
    # Modbus TCP请求参数常量定义
    TRANSACTION_ID = 1  # 事务标识符
    PROTOCOL_ID = 0  # 协议标识符：0表示Modbus协议
    LENGTH = 6  # 后续字节数：功能码(1) + 起始地址(2) + 寄存器数量(2) + 单元标识符(1)
    UNIT_ID = 1  # 单元标识符：从站地址
    FUNCTION_CODE = 3  # 功能码：3表示读取保持寄存器
    REGISTER_COUNT = 1  # 读取寄存器数量

    # 构造Modbus TCP请求
    request = struct.pack('>HHHBBHH',
                          TRANSACTION_ID,
                          PROTOCOL_ID,
                          LENGTH,
                          UNIT_ID,
                          FUNCTION_CODE,
                          address,
                          REGISTER_COUNT)

    try:
        client.send(request)
        response = client.recv(1024)

        # 解析Modbus响应
        if len(response) >= 11:
            resp_function_code = response[7]
            if resp_function_code == FUNCTION_CODE:
                value = struct.unpack('>H', response[9:11])[0]
                print(f"寄存器 {address} 读取值 {value} 成功")
                return value
            elif resp_function_code == FUNCTION_CODE + 0x80:
                error_code = response[8]
                error_msg = {
                    1: "非法功能", 2: "非法数据地址",3: "非法数据值", 4: "从站设备故障"
                }.get(error_code, "未知错误")
                print(f"寄存器 {address} 读取失败: {error_msg}")
                return None
        print(f"寄存器 {address} 读取响应异常: {response.hex()}")
        return None
    except Exception as e:
        print(f"寄存器 {address} 读取异常: {str(e)}")
        return None
