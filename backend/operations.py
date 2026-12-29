#!/usr/bin/env python
# -*- coding: utf-8 -*-

import datetime
import json
import os
import socket
import struct
import sys

import pymysql

# 默认值

DEFAULT_MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
DEFAULT_MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
DEFAULT_MYSQL_USER = os.getenv("MYSQL_USER", "monitor")
DEFAULT_MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
DEFAULT_MYSQL_DB = os.getenv("MYSQL_DATABASE", "industrial_data_acquisition")

DEFAULT_TIME_UNIT = "minute"
DEFAULT_LIMIT = 60

TIME_UNIT_SECONDS = {
    "second": 1,
    "sec": 1,
    "s": 1,
    "秒": 1,
    "秒级": 1,
    "minute": 60,
    "min": 60,
    "m": 60,
    "分钟": 60,
    "分钟级": 60,
    "hour": 3600,
    "h": 3600,
    "小时": 3600,
    "小时级": 3600,
    "day": 86400,
    "d": 86400,
    "天": 86400,
    "天级": 86400,
}

# 电压传感器地址映射表
VOLTAGE_ADDRESS_MAP = {
    "voltage_a": 2000,  # A相电压
    "voltage_b": 2001,  # B相电压
    "voltage_c": 2002,  # C相电压
    "voltage_ab": 2003,  # AB线电压
    "voltage_bc": 2004,  # BC线电压
    "voltage_ca": 2005,  # CA线电压
    "voltage_avg": 2006  # 平均电压
}

# 电压显示名称映射
VOLTAGE_DISPLAY_NAMES = {
    "voltage": "电压",
    "voltage_a": "A相电压",
    "voltage_b": "B相电压",
    "voltage_c": "C相电压",
    "voltage_ab": "AB线电压",
    "voltage_bc": "BC线电压",
    "voltage_ca": "CA线电压",
    "voltage_avg": "平均电压"
}

# 初始化为空字典
args_dict = {}

# 尝试从命令行获取 JSON 参数
if len(sys.argv) > 1:
    json_str = sys.argv[1]
    try:
        args_dict = json.loads(json_str)
    except json.JSONDecodeError as e:
        print("参数不是有效的 JSON 格式:", e)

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


def _get_sensor_history(extra_key, limit=None):
    sql = "SELECT ts, value FROM sensor_data WHERE extra = %s ORDER BY ts DESC"
    params = [extra_key]
    if limit is not None:
        sql += " LIMIT %s"
        params.append(limit)
    conn = _get_mysql_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()
    finally:
        conn.close()
    return rows or []


def _parse_time_unit(time_unit):
    if time_unit in (None, ""):
        time_unit = DEFAULT_TIME_UNIT
    unit_key = str(time_unit).strip().lower()
    bucket_seconds = TIME_UNIT_SECONDS.get(unit_key)
    if bucket_seconds is None:
        return None, "error: time_unit must be second/minute/hour/day"
    return bucket_seconds, None


def _parse_limit(limit):
    if limit in (None, ""):
        limit = DEFAULT_LIMIT
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        return None, "error: limit must be int"
    if limit <= 0:
        return None, "error: limit must be positive"
    return limit, None


def query(data):
    """
    query接口: 从数据库读取电压历史数据，返回柱状图格式

    data字典数据:
        sensor: str 使用 sensor_data.extra 作为关键词
        time_unit: str 时间区间单位(second/minute/hour/day)，用于生成时间间隔
        limit: int 最近数据条数(默认60)
    """
    # 判断传参的sensor是否存在
    if data.get("sensor") is not None:
        sensor_type = data["sensor"]
        if sensor_type in (None, ""):
            return {
                'msg': 'error: 参数中未提供 sensor 字段',
                'data': {
                    'returnData': None
                }
            }

        print("请求的电压传感器:", sensor_type)

        time_unit = data.get("time_unit")
        bucket_seconds, error_msg = _parse_time_unit(time_unit)
        if error_msg:
            return {
                'msg': error_msg,
                'data': {
                    'returnData': None
                }
            }

        limit, error_msg = _parse_limit(data.get("limit"))
        if error_msg:
            return {
                'msg': error_msg,
                'data': {
                    'returnData': None
                }
            }

        try:
            history_rows = _get_sensor_history(sensor_type, limit=limit)
        except Exception as e:
            return {
                'msg': f'error: {str(e)}',
                'data': {
                    'returnData': None
                }
            }

        if not history_rows:
            return {
                'msg': f'error: 数据库中未找到extra={sensor_type}的数据',
                'data': {
                    'returnData': None
                }
            }

        history_rows = list(reversed(history_rows))
        total = len(history_rows)
        now = datetime.datetime.now()
        if total == 1:
            category_times = [now]
        else:
            start_ts = now - datetime.timedelta(seconds=bucket_seconds * (total - 1))
            category_times = [
                start_ts + datetime.timedelta(seconds=bucket_seconds * idx)
                for idx in range(total)
            ]
        categories = []
        values = []
        for ts in category_times:
            categories.append(ts.strftime("%Y-%m-%d %H:%M:%S"))
        for _, value in history_rows:
            # 电压值转换（根据实际传感器协议调整，假设精度为0.1V）
            try:
                values.append(float(value) / 10.0)
            except (TypeError, ValueError):
                return {
                    'msg': f'error: 数据库中extra={sensor_type}的value无法转换为数值',
                    'data': {
                        'returnData': None
                    }
                }

        # 构建电压柱状图格式数据
        chart_data = build_voltage_chart_data(sensor_type, values, categories=categories)

        return {
            'msg': 'success',
            'data': chart_data
        }
    else:
        # 处理没有传入 sensor 参数的情况
        return {
            'msg': 'error: 参数中未提供 sensor 字段',
            'data': {
                'returnData': None
            }
        }


def build_voltage_chart_data(sensor_type, voltage_values, categories=None):
    """
    构建电压柱状图格式数据
    """
    # 获取电压传感器显示名称
    display_name = VOLTAGE_DISPLAY_NAMES.get(sensor_type, sensor_type)
    if categories is None:
        categories = [display_name]

    if isinstance(voltage_values, list):
        data_values = voltage_values if voltage_values else [0]
    else:
        data_values = [voltage_values] if voltage_values is not None else [0]

    # 构建柱状图数据结构
    chart_data = {
        "categories": categories,
        "series": [{
            "name": f"{display_name}监测",
            "data": data_values,
            "unit": "V"  # 添加电压单位
        }]
    }

    return chart_data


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


# 测试示例
if __name__ == "__main__":
    # 测试各种电压传感器
    test_cases = [
        {"sensor": "voltage_a"},
        {"sensor": "voltage_b"},
        {"sensor": "voltage_ab"},
        {"sensor": "voltage_avg"},
        {"sensor": "unknown_voltage"},
        {}
    ]

    for i, test_data in enumerate(test_cases):
        print(f"\n=== 测试用例 {i + 1} ===")
        result = query(test_data)
        print("测试结果:", json.dumps(result, indent=2, ensure_ascii=False))
