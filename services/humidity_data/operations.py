#!/usr/bin/env python
# -*- coding: utf-8 -*-
import pymysql

# 从你的原工具文件中导入数据库配置
from plc_utils import (
    DEFAULT_MYSQL_HOST,
    DEFAULT_MYSQL_PORT,
    DEFAULT_MYSQL_USER,
    DEFAULT_MYSQL_PASSWORD,
    DEFAULT_MYSQL_DB,
)

def get_db_conn():
    """获取数据库连接"""
    return pymysql.connect(
        host=DEFAULT_MYSQL_HOST,
        port=DEFAULT_MYSQL_PORT,
        user=DEFAULT_MYSQL_USER,
        password=DEFAULT_MYSQL_PASSWORD,
        database=DEFAULT_MYSQL_DB,
        charset="utf8mb4",
    )

def query(sensor_type, time_unit, limit):
    conn = get_db_conn()
    try:
        with conn.cursor() as cursor:
            sql = """
                SELECT ts, value 
                FROM sensor_data 
                WHERE sensor_id = %s 
                ORDER BY ts DESC 
                LIMIT %s
            """
            cursor.execute(sql, (sensor_type, int(limit)))
            rows = cursor.fetchall()
            rows = list(reversed(rows))
            categories = [ts.strftime("%Y-%m-%d %H:%M:%S") for ts, _ in rows]
            values = [float(value) for _, value in rows]
            return {
                "categories": categories,
                "series": [{"data": values}]
            }
    finally:
        conn.close()
