#!/usr/bin/env python
# -*- coding: utf-8 -*-

from pymodbus.client import ModbusTcpClient
import os
import re

def Spider(data):
    """
    读取噪声传感器的值（分贝值 dB）
    
    汇川 PLC Modbus TCP 数据采集接口。
    读取 D 保持寄存器的原始整数值。

    参数 data 字典：
        address: str  PLC 寄存器地址，例如 "D2000" 或 "2000"

    返回字典：
        msg: "success" 或错误信息
        data: {"out_value": str 或 None}
    """
    plc_address = data.get("address", "")
    if not plc_address:
        return {
            "msg": "address 参数不能为空",
            "data": {"out_value": None}
        }

    # 提取寄存器地址数字部分（兼容 "D2000"、"2000"、"D2000.0" 等）
    match = re.search(r"\d+", plc_address)
    if not match:
        return {
            "msg": f"地址格式错误，无法提取数字：{plc_address}",
            "data": {"out_value": None}
        }
    register_addr = int(match.group())

    # 默认Modbus TCP连接配置
    PLC_IP = os.getenv("PLC_IP", "127.0.0.1")      # PLC IP
    PLC_PORT = 502                # Modbus TCP 默认端口
    client = ModbusTcpClient(PLC_IP, port=PLC_PORT, timeout=3)

    try:
        # 建立连接
        if not client.connect():
            return {
                "msg": f"无法连接到 PLC {PLC_IP}:{PLC_PORT}",
                "data": {"out_value": None}
            }

        # 读取保持寄存器（汇川D寄存器对应Modbus保持寄存器）
        response = client.read_holding_registers(address=register_addr, count=1)

        # 检查读取是否成功
        if response.isError():
            return {
                "msg": f"读取寄存器失败：{str(response)}",
                "data": {"out_value": None}
            }

        # 提取原始整数值
        value = response.registers[0]
        #value = value/10  # 实际值=原始值/10

        return {
            "msg": "success",
            "data": {"out_value": value}
        }

    except Exception as e:
        return {
            "msg": f"读取过程异常：{str(e)}",
            "data": {"out_value": None}
        }
    finally:
        # 无论成功或失败，关闭连接
        client.close()
