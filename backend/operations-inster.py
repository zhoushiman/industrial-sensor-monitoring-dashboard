#!/usr/bin/env python
# -*- coding: utf-8 -*-
import datetime
import json
import os
import socket
import struct
import sys

import pymysql

DEFAULT_PLC_IP = os.getenv("PLC_IP", "127.0.0.1")
DEFAULT_PLC_PORT = int(os.getenv("PLC_PORT", "502"))

DEFAULT_MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
DEFAULT_MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
DEFAULT_MYSQL_USER = os.getenv("MYSQL_USER", "monitor")
DEFAULT_MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
DEFAULT_MYSQL_DB = os.getenv("MYSQL_DATABASE", "industrial_data_acquisition")

SENSOR_ADDRESS_MAP = [
    ("电压（0.1V)", 2000, "voltage"),
    ("电流(0.01A）", 2001, "current"),
    ("瞬时有功率(W)", 2002, "instantaneous_active_rate"),
    ("功率因数(0.001COS)", 2003, "power_factor"),
    ("频率(0.01Hz)", 2004, "frequency"),
    ("总有功电能(0.01kw.h)", 2005, "total_active_energy"),
    ("总用水量（0.01m3）", 2010, "total_water_usage"),
    ("温度值（0.1°C)", 2020, "temperature"),
    ("湿度值（0.1°C)", 2021, "humidity"),
    ("噪音值（dB）", 2030, "noise_level"),
    ("烟感状态（1报警，0正常）", 2040, "smoke_status"),
    ("x轴倾斜角度（0.01°）", 2050, "x_axis_tilt_angle"),
    ("y轴倾斜角度（0.01°）", 2051, "y_axis_tilt_angle"),
    ("Z轴倾斜角度（0.01°）", 2052, "z_axis_tilt_angle"),
    ("长度值（0.1mm）", 2060, "length"),
    ("大气压值（0.1kpa）", 2070, "atmospheric_pressure"),
    ("瞬时风速(0.1*M/S)", 2080, "instantaneous_wind_speed"),
    ("pH 测量值", 2090, "ph"),
    ("溶解氧饱和度（1为100%；浮点数大端）", 2100, "dissolved_oxygen_saturation"),
    ("浊度值（UNT）", 2110, "turbidity"),
    ("含水率实时值（0.1%RH)", 2120, "moisture"),
    ("CO2（ppm）", 2130, "co2"),
    ("光照度（Lux ）", 2140, "illuminance"),
]

def query(data):
    """
    query接口:无描述

    data字典数据:
        machineCode: int 无描述

        sensorName: str 无描述

    返回数据中data字段必填并以约定格式返回data字典:
        returnData: str 无描述

    """
    # 方法具体代码逻辑
    if not isinstance(data, dict):
        data = {}

    sensor_name = data.get("sensorName")
    #地址通过
    address = data.get("address")
    plc_ip = DEFAULT_PLC_IP
    port = DEFAULT_PLC_PORT
    machine_code = data.get("machineCode")
    unit = data.get("unit")
    quality = data.get("quality")
    extra = data.get("extra")

    if machine_code == "":
        machine_code = None
    if unit == "":
        unit = None
    if quality in (None, ""):
        quality = 0
    if extra == "":
        extra = None

    if sensor_name in (None, "") and address in (None, ""):
        try:
            port = int(port)
        except (TypeError, ValueError):
            return {
                'msg': 'port must be int',
                'data': {'returnData': None}
            }

        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.settimeout(5)
        results = []
        errors = []
        try:
            client.connect((plc_ip, port))
            for item_name, item_address, item_extra in SENSOR_ADDRESS_MAP:
                value = read_register(client, int(item_address))
                if value is None:
                    results.append({
                        'sensorName': item_name,
                        'address': item_address,
                        'value': None,
                        'error': 'read_register failed'
                    })
                    errors.append(item_name)
                    continue

                insert_sensor_data(
                    sensor_id=item_name,
                    ts=datetime.datetime.now(),
                    value=value,
                    quality=quality,
                    unit=unit,
                    extra=item_extra,
                    machine=machine_code,
                    ip_address=plc_ip,
                )
                results.append({
                    'sensorName': item_name,
                    'address': item_address,
                    'value': value
                })
        finally:
            client.close()

        msg = 'success' if not errors else 'partial success: ' + ", ".join(errors)
        return {
            'msg': msg,
            'data': {'returnData': results}
        }

    missing_fields = [name for name, value in {
        "sensorName": sensor_name,
        "address": address,
    }.items() if value in (None, "")]

    if missing_fields:
        return {
            'msg': 'missing fields: ' + ", ".join(missing_fields),
            'data': {'returnData': None}
        }

    try:
        address = int(address)
        port = int(port)
    except (TypeError, ValueError):
        return {
            'msg': 'address/port must be int',
            'data': {'returnData': None}
        }

    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.settimeout(5)
    try:
        client.connect((plc_ip, port))
        value = read_register(client, address)
    finally:
        client.close()

    if value is None:
        return {
            'msg': 'read_register failed',
            'data': {'returnData': None}
        }

    insert_sensor_data(
        sensor_id=sensor_name,
        ts=datetime.datetime.now(),
        value=value,
        quality=quality,
        unit=unit,
        extra=extra,
        machine=machine_code,
        ip_address=plc_ip,
    )

    # 以固定格式返回数据
    data = {
        'returnData': value
    }
    return {
        'msg': 'success',
        'data': data
    }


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

# 读内存地址方法（保持不变）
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
                    1: "非法功能",
                    2: "非法数据地址",
                    3: "非法数据值",
                    4: "从站设备故障"
                }.get(error_code, "未知错误")
                print(f"寄存器 {address} 读取失败: {error_msg}")
                return None
        print(f"寄存器 {address} 读取响应异常: {response.hex()}")
        return None
    except Exception as e:
        print(f"寄存器 {address} 读取异常: {str(e)}")
        return None
