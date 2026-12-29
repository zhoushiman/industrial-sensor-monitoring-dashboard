#!/usr/bin/env python
# -*- coding: utf-8 -*-
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
import operations

app = FastAPI()

# 允许前端跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 原有的接口路径（留着兼容其他调用）
@app.get("/query")
def query_data(
    sensor: str = Query(..., description="传感器ID，如 voltage"),
    time_unit: str = Query("second", description="时间单位"),
    limit: int = Query(10, description="获取条数")
):
    try:
        data = operations.query(sensor, time_unit, limit)
        return {"code": 200, "msg": "success", "data": data}
    except Exception as e:
        return {"code": 500, "msg": f"error: {str(e)}", "data": None}

@app.get("/api/query")
def api_query(
    sensor: str = Query(..., description="传感器ID"),
    time_unit: str = Query("minute", description="时间单位"),
    limit: int = Query(10, description="获取条数")
):
    try:
        data = operations.query(sensor, time_unit, limit)
        return {"code": 200, "msg": "success", "data": data}
    except Exception as e:
        return {"code": 500, "msg": f"error: {str(e)}", "data": None}

@app.get("/")
def root():
    return {"code": 200, "msg": "Industrial Data API is running"}
