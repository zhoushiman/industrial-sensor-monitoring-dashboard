#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os
import socket
import struct
import re

# 地址映射表：寄存器地址 -> (传感器ID, 中文描述)
ADDRESS_MAP = {
    2000: ("voltage", "电压 (0.1V)"),
    2001: ("current", "电流 (0.01A)"),
    2003: ("power_factor", "功率因数 (0.001COS)"),
    2004: ("frequency", "频率 (0.01Hz)"),
    2005: ("total_active_energy", "总有功电能 (0.01kw.h)"),
    2010: ("total_water_usage", "总用水量 (0.01m3)"),
    2020: ("humidity", "湿度值 (0.1°C)"),
    2021: ("temperature", "温度值 (0.1°C)"),
    2030: ("noise_level", "噪音值 (dB)"),
    2050: ("x_axis_tilt_angle", "X轴倾斜角度 (0.01°)"),
    2051: ("y_axis_tilt_angle", "Y轴倾斜角度 (0.01°)"),
    2052: ("z_axis_tilt_angle", "Z轴倾斜角度 (0.01°)"),
}


def collect_plc(data):
    """
    collect_plc接口：根据寄存器地址读取PLC传感器数值

    data字典数据:
        register_address: str 寄存器地址（必填）
        PLC配置信息

    返回数据中data字段必填并以约定格式返回data字典:
        value: float/None 读取到的数值，失败时为None
        sensor_id: str 传感器英文标识
        sensor_desc: str 传感器中文描述
        register_address: int 寄存器地址

    """
    register_address = data.get("register_address")
    if register_address is None:
        return {
            'msg': 'error: register_address 不能为空',
            'data': {
                'value': None,
                'sensor_id': None,
                'sensor_desc': None,
                'register_address': None
            }
        }
    
     # 从字符串中提取数字（兼容 "2000" 或 "D2000" 格式）
    match = re.search(r"\d+", str(register_address))
    if not match:
        return {
            'msg': f'error: 地址格式错误，无法提取数字: {register_address}',
            'data': {
                'value': None,
                'sensor_id': None,
                'sensor_desc': None,
                'register_address': register_address
            }
        }
    register_address = int(match.group())
    
    # 从映射表获取传感器信息
    if register_address not in ADDRESS_MAP:
        return {
            'msg': f'error: 寄存器地址 {register_address} 未在映射表中定义',
            'data': {
                'value': None,
                'sensor_id': None,
                'sensor_desc': None,
                'register_address': register_address
            }
        }
    sensor_id, sensor_desc = ADDRESS_MAP[register_address]

    plc_ip = data.get("plc_ip", os.getenv("PLC_IP", "127.0.0.1"))
    plc_port = data.get("plc_port", 502)

    value = None
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(3)
        sock.connect((plc_ip, plc_port))

        transaction_id = 1
        protocol_id = 0
        length = 6
        unit_id = 1
        function_code = 3
        register_count = 1
        request = struct.pack('>HHHBBHH', transaction_id, protocol_id, length,
                              unit_id, function_code, register_address, register_count)

        sock.send(request)
        response = sock.recv(1024)
        sock.close()

        if len(response) >= 11 and response[7] == function_code:
            value = struct.unpack('>H', response[9:11])[0]
    except Exception as e:
        return {
            'msg': f'采集失败: {str(e)}',
            'data': {
                'value': None,
                'sensor_id': sensor_id,
                'sensor_desc': sensor_desc,
                'register_address': register_address
            }
        }

    return {
        'msg': 'success',
        'data': {
            'value': value,
            'sensor_id': sensor_id,
            'sensor_desc': sensor_desc,
            'register_address': register_address
        }
    }
    
#print(collect_plc({"register_address": 2000}))
