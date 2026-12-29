#!/usr/bin/env python
# -*- coding: utf-8 -*-

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import io
import requests
import os
import uuid
import tempfile
from minio import Minio

plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'WenQuanYi Micro Hei']
plt.rcParams['axes.unicode_minus'] = False

# ---------- MinIO 配置 ----------
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "replace-with-minio-access-key")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "replace-with-minio-secret-key")
IMAGE_BUCKET = "viz-results"

def get_minio_client():
    return Minio(MINIO_ENDPOINT,
                 access_key=MINIO_ACCESS_KEY,
                 secret_key=MINIO_SECRET_KEY,
                 secure=False)

def upload_to_minio(local_path, bucket_name=IMAGE_BUCKET):
    client = get_minio_client()
    object_name = f"chart_{uuid.uuid4().hex}.png"
    if not client.bucket_exists(bucket_name):
        client.make_bucket(bucket_name)
    client.fput_object(bucket_name, object_name, local_path)
    return f"http://{MINIO_ENDPOINT}/{bucket_name}/{object_name}"

def load_from_url(url):
    resp = requests.get(url)
    resp.raise_for_status()
    return pd.read_csv(io.BytesIO(resp.content))

def save_and_upload(plt_obj):
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
        plt_obj.savefig(tmp.name, bbox_inches='tight', dpi=150)
        tmp_path = tmp.name
    plt_obj.close()
    url = upload_to_minio(tmp_path)
    os.unlink(tmp_path)
    return url

# ==================== 接口 1：折线图 ====================
def visualize_line_chart(data):
    """
    生成特征随时间变化的折线图（子图方式，每个特征独立显示）
    参数：
        in_url : 要可视化的 CSV 数据 URL
    返回：
        {'msg': 'success', 'data': {'out_url': 'http://...'}}
    """
    in_url = data.get('in_url')
    if not in_url:
        return {'msg': 'error', 'data': {'error': 'in_url 不能为空'}}

    try:
        df = load_from_url(in_url)

        # 处理时间列
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            time_col = 'timestamp'
        else:
            time_col = None
   
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        if not numeric_cols:
            return {'msg': 'error', 'data': {'error': '没有有效的数值列可绘图'}}

        # 取前200条
        plot_df = df if len(df) <= 200 else df.head(200)

        # 确定横轴
        if time_col:
            x = plot_df[time_col]
        else:
            x = plot_df.index

        # 子图布局：每个特征一个子图
        n = len(numeric_cols)
        fig, axes = plt.subplots(n, 1, figsize=(12, 3 * n), sharex=True)
        if n == 1:
            axes = [axes]

        for ax, col in zip(axes, numeric_cols):
            ax.plot(x, plot_df[col], label=col, linewidth=1.5)
            ax.set_ylabel(col, fontsize=10)
            ax.grid(True, linestyle='--', alpha=0.6)
            ax.legend(loc='upper right')

        # 最下面的子图设置 x 轴标签
        axes[-1].set_xlabel('时间' if time_col else '样本序号', fontsize=12)
        fig.suptitle('传感器数据时间序列', fontsize=14)
        plt.tight_layout(rect=[0, 0, 1, 0.97])  

        out_url = save_and_upload(plt)
        return {'msg': 'success', 'data': {'out_url': out_url}}
    except Exception as e:
        return {'msg': 'error', 'data': {'error': f'折线图生成失败: {str(e)}'}}

# ==================== 接口 2：柱状图（特征均值） ====================
def visualize_bar_chart(data):
    """
    生成各特征平均值的柱状图
    """
    in_url = data.get('in_url')
    if not in_url:
        return {'msg': 'error', 'data': {'error': 'in_url 不能为空'}}

    try:
        df = load_from_url(in_url)

        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        if not numeric_cols:
            return {'msg': 'error', 'data': {'error': '没有数值列可绘图'}}

        means = df[numeric_cols].mean().sort_values()

        fig, ax = plt.subplots(figsize=(10, 6))
        means.plot(kind='bar', ax=ax, color='skyblue')
        ax.set_title('各特征平均值')
        ax.set_ylabel('均值')
        ax.set_xlabel('特征')
        ax.grid(axis='y')

        out_url = save_and_upload(plt)
        return {'msg': 'success', 'data': {'out_url': out_url}}
    except Exception as e:
        return {'msg': 'error', 'data': {'error': f'柱状图生成失败: {str(e)}'}}

# ==================== 接口 3：热力图（相关性矩阵） ====================
def visualize_heatmap(data):
    """
    生成特征间相关性热力图
    """
    in_url = data.get('in_url')
    if not in_url:
        return {'msg': 'error', 'data': {'error': 'in_url 不能为空'}}

    try:
        df = load_from_url(in_url)

        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        if len(numeric_cols) < 2:
            return {'msg': 'error', 'data': {'error': '至少需要两个数值列才能计算相关性'}}

        corr = df[numeric_cols].corr()

        fig, ax = plt.subplots(figsize=(8, 6))
        sns.heatmap(corr, annot=True, fmt='.2f', cmap='coolwarm', square=True, ax=ax)
        ax.set_title('特征相关性热力图')

        out_url = save_and_upload(plt)
        return {'msg': 'success', 'data': {'out_url': out_url}}
    except Exception as e:
        return {'msg': 'error', 'data': {'error': f'热力图生成失败: {str(e)}'}}
    

feat_url = "http://localhost:9000/featured-data/featured_49c5dc59a35b4d43aa050b45de4ebf82.csv"

line_result = visualize_line_chart({'in_url': feat_url})
print("折线图:", line_result)

bar_result = visualize_bar_chart({'in_url': feat_url})
print("柱状图:", bar_result)

heat_result = visualize_heatmap({'in_url': feat_url})
print("热力图:", heat_result)
