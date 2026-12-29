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
DATA_BUCKET = "featured-data"

def get_minio_client():
    return Minio(MINIO_ENDPOINT,
                 access_key=MINIO_ACCESS_KEY,
                 secret_key=MINIO_SECRET_KEY,
                 secure=False)

def upload_to_minio(local_path, bucket_name=DATA_BUCKET):
    client = get_minio_client()
    object_name = f"featured_{uuid.uuid4().hex}.csv"
    if not client.bucket_exists(bucket_name):
        client.make_bucket(bucket_name)
    client.fput_object(bucket_name, object_name, local_path)
    return f"http://{MINIO_ENDPOINT}/{bucket_name}/{object_name}"

def load_from_url(url):
    resp = requests.get(url)
    resp.raise_for_status()
    return pd.read_csv(io.BytesIO(resp.content))

# ---------- 特征工程接口 ----------
def feature_engineer(data):
    """
    特征工程：
        - Z-score 标准化（数值列）
        - 方差过滤：移除方差小于 threshold 的特征（默认 0.1）
    参数：
        in_url              : 清洗后 CSV URL
        variance_threshold  : 方差阈值（可选，默认 0.1）
    返回：
        {'msg': 'success', 'data': {'out_url': '...'}}
    """
    in_url = data.get('in_url')
    if not in_url:
        return {'msg': 'error', 'data': {'error': 'in_url 不能为空'}}

    threshold = data.get('variance_threshold', 0.1)

    try:
        df = load_from_url(in_url)

        # 保留时间列
        time_col = None
        if 'timestamp' in df.columns:
            time_col = 'timestamp'
            df_time = df[time_col]
            df = df.drop(columns=[time_col])

        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        if not numeric_cols:
            return {'msg': 'error', 'data': {'error': '没有数值列可处理'}}

        df_num = df[numeric_cols].copy()

        # Z-score 标准化
        df_std = (df_num - df_num.mean()) / df_num.std()

        # 方差过滤
        variances = df_std.var()
        keep_cols = variances[variances >= threshold].index.tolist()
        if not keep_cols:
            return {'msg': 'error', 'data': {'error': f'所有特征方差均小于 {threshold}'}}

        df_selected = df_std[keep_cols]

        # 重组
        if time_col:
            df_selected.insert(0, time_col, df_time)

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as tmp:
            df_selected.to_csv(tmp.name, index=False)
            tmp_path = tmp.name

        out_url = upload_to_minio(tmp_path)
        os.unlink(tmp_path)
        return {'msg': 'success', 'data': {'out_url': out_url}}
    except Exception as e:
        return {'msg': 'error', 'data': {'error': f'特征工程失败: {str(e)}'}}


'''result = feature_engineer({'in_url': 'http://localhost:9000/cleaned-data/cleaned_f892ffb9dc794c19a567274dada534a7.csv'})
print(result)'''
