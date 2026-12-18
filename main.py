# -*- coding: utf-8 -*-
# @Time    : 2025/10/20 10:45
# @Author  : lwc
# @File    : main.py
# @Description :

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import uvicorn
from app.utils.helper import get_config
from app.api.router import api_router
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.time_job import (
    api_agent_watchdog, api_suite_status_watchdog, api_plan_analysis_watchdog,
    api_case_analysis_worker_manager, testing_overtime_watchdog,
)
import asyncio
from contextlib import asynccontextmanager
from app.mcp.server import mcp_app
from app.schemas.base import ResultStatus


PROJECT_NAME=get_config().get("base").get("project_name")
VERSION=get_config().get("base").get("version")
API_STR=get_config().get("base").get("back_api_str")

@asynccontextmanager
async def lifespan(app:FastAPI):
    asyncio.create_task(api_agent_watchdog())
    asyncio.create_task(api_suite_status_watchdog())
    asyncio.create_task(api_plan_analysis_watchdog())
    asyncio.create_task(api_case_analysis_worker_manager())
    overtime = asyncio.create_task(testing_overtime_watchdog())
    try:
        yield
    finally:
        overtime.cancel()
        await asyncio.gather(overtime, return_exceptions=True)

@asynccontextmanager
async def combined_lifespan(app: FastAPI):
    async with lifespan(app):
        async with mcp_app.lifespan(app):
            yield


app = FastAPI(title=PROJECT_NAME, version=VERSION, lifespan=combined_lifespan)


def api_error_response(result_status: int, message: str):
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "status": result_status,
            "message": message,
            "data": {},
        },
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    message = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    if exc.status_code == status.HTTP_401_UNAUTHORIZED:
        result_status = ResultStatus.UNAUTHORIZED
    elif exc.status_code == status.HTTP_403_FORBIDDEN:
        result_status = ResultStatus.FORBIDDEN
    else:
        result_status = ResultStatus.FAIL
    return api_error_response(result_status, message)


@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(request: Request, exc: RequestValidationError):
    return api_error_response(ResultStatus.FAIL, "请求参数校验失败")


@app.exception_handler(ResponseValidationError)
async def response_validation_exception_handler(request: Request, exc: ResponseValidationError):
    return api_error_response(ResultStatus.FAIL, "服务响应数据校验失败")


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return api_error_response(ResultStatus.FAIL, "服务器内部错误")

app.add_middleware(
    CORSMiddleware,
    # allow_origins=build_allowed_origins(),
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],  # 允许所有方法
    allow_headers=["*"],  # 允许所有头
    # expose_headers=["set-cookie"]
)

# app = FastAPI(title=PROJECT_NAME, version=VERSION)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.include_router(api_router, prefix=API_STR)
app.mount("/mcp", mcp_app)



# @asynccontextmanager
# async def lifespan(app:FastAPI):
#     asyncio.create_task(api_agent_watchdog())
#     yield

# app.router.lifespan_context = lifespan

if __name__ == '__main__':
    uvicorn.run(app="main:app", host=r"0.0.0.0", port=8000, reload=False)
