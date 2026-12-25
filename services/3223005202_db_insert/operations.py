#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os
import datetime
import pymysql


def db_insert(data):
    """
    db_insert接口：将采集到的传感器数据存入MySQL数据库

    data字典数据（直接传入采集组件的返回结果）:
        value: float/None 传感器数值
        sensor_id: str 传感器英文标识
        sensor_desc: str 传感器中文描述

    返回数据中data字段必填并以约定格式返回data字典:
        inserted_id: int 插入记录的自增ID，失败时为None
        sensor_id: str 传感器英文标识

    """
    # 从data中提取关键字段
    value = data.get("value")
    sensor_id = data.get("sensor_id")
    sensor_desc = data.get("sensor_desc")

    # 校验必要字段
    if value is None:
        return {
            'msg': '入库失败: value为空，无法入库',
            'data': {
                'inserted_id': None,
                'sensor_id': sensor_id,
            }
        }
    if not sensor_id:
        return {
            'msg': '入库失败: sensor_id为空',
            'data': {
                'inserted_id': None,
                'sensor_id': None,
            }
        }

    # 数据库连接配置
    conn = pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "monitor"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=os.getenv("MYSQL_DATABASE", "sensor_data_dev"),
        charset="utf8mb4",
        autocommit=True
    )

    try:
        with conn.cursor() as cursor:
            sql = """
                INSERT INTO sensor_data
                (sensor_id, ts, value, quality, unit, extra, machine, ip_address)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """
            cursor.execute(sql, (
                sensor_id,
                datetime.datetime.now(),
                value,
                1,                    # quality 固定为1
                "1",                  # unit 固定为1
                sensor_desc,          # extra 存储中文描述
                0,                    # machine 固定为0
                None                  # ip_address 不再需要，传None
            ))
            inserted_id = cursor.lastrowid
    except Exception as e:
        conn.close()
        return {
            'msg': f'入库失败: {str(e)}',
            'data': {
                'inserted_id': None,
                'sensor_id': sensor_id
            }
        }

    conn.close()
    return {
        'msg': 'success',
        'data': {
            'inserted_id': inserted_id,
            'sensor_id': sensor_id
        }
    }

'''
insert_result = db_insert({'value': 2290, 'sensor_id': 'voltage', 'sensor_desc': '电压 (0.1V)', 'register_address': 2000})
if insert_result["msg"] == "success":
    print("入库成功")
else:
    print(f"入库失败: {insert_result['msg']}")
'''
