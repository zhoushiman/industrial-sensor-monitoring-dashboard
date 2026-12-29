#!/usr/bin/env python
# -*- coding: utf-8 -*-

import pandas as pd
from sqlalchemy import create_engine
import os
import uuid
import tempfile
from minio import Minio
from minio.error import S3Error

# ---------- MinIO 配置 ----------
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "replace-with-minio-access-key")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "replace-with-minio-secret-key")
DATA_BUCKET = "cleaned-data"
# ---------- 数据库配置 ----------
HOST = os.getenv("MYSQL_HOST", "localhost")
PORT = int(os.getenv("MYSQL_PORT", "3306"))
USER = os.getenv("MYSQL_USER", "replace-with-local-username")
PASSWORD = os.getenv("MYSQL_PASSWORD", "replace-with-local-password")
 
def get_minio_client():
    return Minio(MINIO_ENDPOINT,
                 access_key=MINIO_ACCESS_KEY,
                 secret_key=MINIO_SECRET_KEY,
                 secure=False)

def upload_to_minio(local_path, bucket_name=DATA_BUCKET):
    client = get_minio_client()
    object_name = f"raw_{uuid.uuid4().hex}.csv"
    if not client.bucket_exists(bucket_name):
        client.make_bucket(bucket_name)
    client.fput_object(bucket_name, object_name, local_path)
    return f"http://{MINIO_ENDPOINT}/{bucket_name}/{object_name}"

# ---------- 采集接口（从MySQL获取） ----------
def collect_sql_data(data):
    """
    从 MySQL 数据库读取传感器数据，上传至 MinIO 返回 CSV URL。
    参数 data 字典:
        database : 数据库名（默认 sensor_db）
        table_name : 表名（默认 sensor_readings）
        query    : 自定义 SQL（可选）
        limit    : 返回行数限制（可选,默认200条）
    返回：
        {'msg': 'success', 'data': {'out_url': '...'}}
    """
    database = data.get('database', 'sensor_db')
    table_name = data.get('table_name', 'sensor_readings')
    query = data.get('query')
    limit = data.get('limit', 200) 

    try:
        engine = create_engine(f'mysql+pymysql://{USER}:{PASSWORD}@{HOST}:{PORT}/{database}')
        if query is None:
            sql = f"SELECT * FROM {table_name}"
            if limit:
                sql += f" LIMIT {limit}"
        else:
            sql = query
        df = pd.read_sql_query(sql, engine)
        engine.dispose()

        if df.empty:
            return {'msg': 'error', 'data': {'error': '查询结果为空'}}

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as tmp:
            df.to_csv(tmp.name, index=False)
            tmp_path = tmp.name

        out_url = upload_to_minio(tmp_path)
        os.unlink(tmp_path)
        return {'msg': 'success', 'data': {'out_url': out_url}}
    except Exception as e:
        return {'msg': 'error', 'data': {'error': f'采集失败: {str(e)}'}}

# 测试
'''if __name__ == "__main__":
    result = collect_sql_data({
        'limit': 200
    })
    print(result)'''
