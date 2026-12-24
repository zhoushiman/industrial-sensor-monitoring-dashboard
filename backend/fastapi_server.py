#!/usr/bin/env python
# -*- coding: utf-8 -*-

from typing import Dict, Optional
from fastapi import FastAPI, APIRouter, Query
import uvicorn
import routes


class Config:
    def __init__(self, server_id, device_ip):
        self.SERVER_ID = server_id
        self.DEVICE_IP = device_ip
        self.SUB_TOPIC = "e/req/" + server_id
        self.PUB_TOPIC = "e/resp/" + server_id

router = APIRouter(prefix="/api", tags=["统一api路由"])

@router.get("/{func_name}")
def update(
    func_name: str,
    sensor: Optional[str] = Query(None),
    time_unit: Optional[str] = Query("minute"),
    limit: Optional[int] = Query(60),
):
    resp = {"sensor": sensor} if sensor else {}
    resp["time_unit"] = time_unit
    resp["limit"] = limit
    for route in routes.list:
        if route.operation == func_name:
            try:
                output = route.func(resp)
                resp["code"] = 200
                resp["msg"] = output.get("msg", "success")
                resp["data"] = output.get("data", {})
            except Exception as e:
                resp["code"] = 500
                resp["msg"] = str(e)
                resp["data"] = {}
            return resp
    resp["code"] = 404
    resp["msg"] = f"Function {func_name} not found"
    resp["data"] = {}
    return resp

def create_app():
    app = FastAPI()
    app.include_router(router)
    return app

def main():

    app = create_app()
    uvicorn.run(app, host="0.0.0.0", port=8000)

if __name__ == '__main__':
    main()
