#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import json
import threading
import time
import paho.mqtt.client as mqtt
import struct
import atexit
import logging

# 设置日志级别
logging.getLogger("paho").setLevel(logging.WARNING)

# 存储每个主题的最新消息（解析后的数值和原始报文）
topic_messages = {}          # key: topic, value: {'data': value, 'raw_hex': str, 'timestamp': float}
topic_messages_lock = threading.Lock()
# 记录已经订阅的主题，避免重复订阅
subscribed_topics = set()
subscribed_lock = threading.Lock()

mqtt_client = None
mqtt_running = False
mqtt_initialized = False
mqtt_init_done = False


def parse_modbus_rtu(response_bytes):
    """
    解析 Modbus RTU 响应报文，提取第一个寄存器的值（16位无符号整数）。
    支持 03/04/06 功能码响应。
    返回: (数值, 是否成功)  如果失败返回 (None, False)
    """
    if not isinstance(response_bytes, bytes) or len(response_bytes) < 5:
        return None, False

    # 最少需要: 地址(1) + 功能码(1) + 字节数(1) + 数据(至少2字节) + CRC(2)
    if len(response_bytes) < 5:
        return None, False

    func_code = response_bytes[1]
    if func_code in (0x03, 0x04):
        byte_count = response_bytes[2]
        if byte_count >= 2:
            register_value = struct.unpack('>H', response_bytes[3:5])[0]
            return register_value, True
    elif func_code == 0x06:
        if len(response_bytes) >= 8:
            register_value = struct.unpack('>H', response_bytes[4:6])[0]
            return register_value, True
    return None, False


def on_mqtt_connect(client, userdata, flags, rc):
    """MQTT连接回调"""
    global mqtt_initialized, mqtt_running
    if rc == 0:
        print("MQTT connected")
        mqtt_running = True
        mqtt_initialized = True
    else:
        print(f"MQTT connection failed, rc={rc}")
        mqtt_initialized = False
        mqtt_running = False


def on_mqtt_message(client, userdata, msg):
    """MQTT消息回调：接收 Modbus RTU 原始字节，解析成十进制数值，按主题存储"""
    global topic_messages
    raw_bytes = msg.payload
    print(f"\n[收到报文] 主题: {msg.topic}, 长度: {len(raw_bytes)} bytes")
    print(f"Hex: {raw_bytes.hex().upper()}")

    value, ok = parse_modbus_rtu(raw_bytes)
    if ok:
        print(f"[解析] 数值 = {value}")
    else:
        print("[解析] 失败，无法识别报文格式")
        value = None

    with topic_messages_lock:
        topic_messages[msg.topic] = {
            'data': value,
            'raw_hex': raw_bytes.hex(),
            'timestamp': time.time()
        }


def start_mqtt_in_background():
    """在后台启动MQTT客户端（不订阅任何主题，由 query 动态订阅）"""
    global mqtt_client, mqtt_running, mqtt_initialized, mqtt_init_done

    broker_address = os.getenv("MQTT_BROKER", "127.0.0.1")
    port = 1883
    username = os.getenv("MQTT_USERNAME", "")
    password = os.getenv("MQTT_PASSWORD", "")
    client_id = f"dynamic_listener_{int(time.time())}"

    try:
        mqtt_client = mqtt.Client(client_id=client_id)
        mqtt_client.username_pw_set(username, password)
        mqtt_client.on_connect = on_mqtt_connect
        mqtt_client.on_message = on_mqtt_message
        mqtt_client.reconnect_delay_set(min_delay=1, max_delay=30)

        mqtt_client.connect_async(broker_address, port, 60)
        mqtt_client.loop_start()

        # 等待连接建立
        for _ in range(30):
            if mqtt_initialized:
                break
            time.sleep(0.1)

    except Exception as e:
        print(f"MQTT start error: {e}")
    finally:
        mqtt_init_done = True


def ensure_subscribed(topic):
    """确保已订阅某个主题（线程安全）"""
    global mqtt_client, subscribed_topics
    with subscribed_lock:
        if topic in subscribed_topics:
            return True
        if mqtt_client and mqtt_initialized:
            try:
                mqtt_client.subscribe(topic)
                subscribed_topics.add(topic)
                print(f"[订阅] 主题: {topic}")
                return True
            except Exception as e:
                print(f"[订阅失败] {topic}: {e}")
                return False
    return False


def query(data):
    """
    动态订阅主题并获取最新解析的 Modbus 数值。

    参数 data 字典：
        topic: str      必填，要订阅的 MQTT 主题
        wait_timeout: float  等待消息的超时时间（秒），默认 0 表示不等待
        clear: bool           获取后是否清除该主题的消息，默认 False

    返回：
        msg: 'success' 或错误信息
        data: {'returnData': 解析后的十进制数值, 'raw_hex': 原始十六进制字符串（可选）}
    """
    global mqtt_init_done, topic_messages

    try:
        # 确保 MQTT 已初始化
        if not mqtt_init_done:
            for _ in range(20):
                if mqtt_init_done:
                    break
                time.sleep(0.1)
        if not mqtt_initialized:
            return {'msg': 'error: MQTT not connected', 'data': {'returnData': None}}

        topic = data.get("topic")
        if not topic:
            return {'msg': 'error: missing topic parameter', 'data': {'returnData': None}}

        wait_timeout = float(data.get("wait_timeout", 0))
        clear = bool(data.get("clear", False))

        # 动态订阅该主题（如果尚未订阅）
        if not ensure_subscribed(topic):
            return {'msg': 'error: subscribe failed', 'data': {'returnData': None}}

        # 等待消息
        message_to_return = None
        if wait_timeout > 0:
            end_time = time.time() + wait_timeout
            while time.time() < end_time:
                with topic_messages_lock:
                    if topic in topic_messages:
                        message_to_return = topic_messages[topic]['data']
                        break
                time.sleep(0.05)
        else:
            with topic_messages_lock:
                if topic in topic_messages:
                    message_to_return = topic_messages[topic]['data']

        # 清除消息（如果要求）
        if clear and message_to_return is not None:
            with topic_messages_lock:
                if topic in topic_messages:
                    del topic_messages[topic]

        return {
            'msg': 'success',
            'data': {
                'returnData': message_to_return
            }
        }

    except Exception as e:
        return {
            'msg': f'error: {str(e)}',
            'data': {'returnData': None}
        }


def cleanup():
    global mqtt_client, mqtt_running
    if mqtt_client:
        mqtt_client.disconnect()
        mqtt_client.loop_stop()
        mqtt_running = False


# 模块加载时自动启动 MQTT 后台线程
mqtt_thread = threading.Thread(target=start_mqtt_in_background, daemon=True)
mqtt_thread.start()
atexit.register(cleanup)


# 简单的测试入口（仅当直接运行此脚本时执行）
def main():
    import time
    # 等待 MQTT 连接
    for _ in range(30):
        if mqtt_initialized:
            break
        time.sleep(0.1)

    if not mqtt_initialized:
        print("MQTT 连接失败，请检查网络和 Broker")
        return
