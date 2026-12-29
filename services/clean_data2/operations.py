#!/usr/bin/env python
# -*- coding: utf-8 -*-

import pandas as pd
import numpy as np
import io
import requests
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

def get_minio_client():
    return Minio(MINIO_ENDPOINT,
                 access_key=MINIO_ACCESS_KEY,
                 secret_key=MINIO_SECRET_KEY,
                 secure=False)

def upload_to_minio(local_path, bucket_name=DATA_BUCKET):
    client = get_minio_client()
    object_name = f"cleaned_{uuid.uuid4().hex}.csv"
    if not client.bucket_exists(bucket_name):
        client.make_bucket(bucket_name)
    client.fput_object(bucket_name, object_name, local_path)
    return f"http://{MINIO_ENDPOINT}/{bucket_name}/{object_name}"

def load_from_url(url):
    resp = requests.get(url)
    resp.raise_for_status()
    return pd.read_csv(io.BytesIO(resp.content))

# ---------- 清洗接口 ----------
def clean_data2(data):
    """
    清洗传感器数据：
        - 删除重复行
        - 缺失值用该列均值填充（仅数值列）
        - 异常值剔除（3σ原则，任何特征超标则删除该行）
    参数：
        in_url : 原始CSV的MinIO URL
    返回：
        {'msg': 'success', 'data': {'out_url': '...'}}
    """
    in_url = data.get('in_url')
    if not in_url:
        return {'msg': 'error', 'data': {'error': 'in_url 不能为空'}}

    try:
        df = load_from_url(in_url)

        # 去重
        df = df.drop_duplicates()

        # 处理时间列
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df.set_index('timestamp', inplace=True)

        # 数值列
        df_num = df.select_dtypes(include=[np.number])
        if df_num.empty:
            return {'msg': 'error', 'data': {'error': '没有数值列可清洗'}}

        # 均值填充缺失值
        df_num = df_num.fillna(df_num.mean())

        # 更新数值列
        df[df_num.columns] = df_num

        # 异常值检测
        z_scores = np.abs((df_num - df_num.mean()) / df_num.std())
        mask = (z_scores < 3).all(axis=1)
        df = df[mask]

        df.reset_index(inplace=True)
        # 按时间升序排列
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df = df.sort_values('timestamp')  
            df = df.drop(columns=['id'], errors='ignore')
    
        # 保存上传
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as tmp:
            df.to_csv(tmp.name, index=False)
            tmp_path = tmp.name

        out_url = upload_to_minio(tmp_path)
        os.unlink(tmp_path)
        return {'msg': 'success', 'data': {'out_url': out_url}}
    except Exception as e:
        return {'msg': 'error', 'data': {'error': f'清洗失败: {str(e)}'}}

# 测试（需提供有效的 in_url）
'''result = clean_data2({'in_url': 'http://localhost:9000/cleaned-data/raw_565115154ca3461d972d4956a0100aab.csv'})
print(result)'''
