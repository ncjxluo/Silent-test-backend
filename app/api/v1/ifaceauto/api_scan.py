# -*- coding: utf-8 -*-
# @Time    : 2026/6/24
# @Author  : lwc
# @File    : api_scan.py
# @Description : 接口扫描分析接口

from typing import List

from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.ifaceauto.api_scan_schema import (
    ApiScanChangeDetailResponse,
    ApiScanChangeResponse,
    ApiScanLogResponse,
    ApiScanTaskResponse,
    StartApiScanTaskRequest,
    UpdateApiScanChangeStatusRequest,
)
from app.services.ifaceauto.api_scan_service import ApiScanService

router = APIRouter()


@router.post("/start_api_scan_task", response_model=ApiResponse)
async def start_api_scan_task(obj: StartApiScanTaskRequest, current_user_key: str = Depends(get_current_user)):
    res = await ApiScanService.start_api_scan_task(
        obj.task_name, obj.api_project_key, obj.api_branch_key, obj.scan_url, current_user_key
    )
    return ApiResponse(data=res)  # type: ignore


@router.get("/get_api_scan_tasks", response_model=ApiResponse[List[ApiScanTaskResponse]])
async def get_api_scan_tasks(api_project_key: str = None, api_branch_key: str = None,
                             current_user_key: str = Depends(get_current_user)):
    res = await ApiScanService.get_api_scan_tasks(api_project_key, api_branch_key)
    return ApiResponse(data=res)  # type: ignore


@router.get("/get_api_scan_logs", response_model=ApiResponse[List[ApiScanLogResponse]])
async def get_api_scan_logs(task_key: str = None, current_user_key: str = Depends(get_current_user)):
    res = await ApiScanService.get_api_scan_logs(task_key)
    return ApiResponse(data=res)  # type: ignore


@router.get("/get_api_scan_changes", response_model=ApiResponse[List[ApiScanChangeResponse]])
async def get_api_scan_changes(task_key: str = None, current_user_key: str = Depends(get_current_user)):
    res = await ApiScanService.get_api_scan_changes(task_key)
    return ApiResponse(data=res)  # type: ignore


@router.get("/get_api_scan_change_detail", response_model=ApiResponse[ApiScanChangeDetailResponse])
async def get_api_scan_change_detail(change_key: str = None, current_user_key: str = Depends(get_current_user)):
    res = await ApiScanService.get_api_scan_change_detail(change_key)
    return ApiResponse(data=res)  # type: ignore


@router.post("/update_api_scan_change_status", response_model=ApiResponse)
async def update_api_scan_change_status(obj: UpdateApiScanChangeStatusRequest,
                                        current_user_key: str = Depends(get_current_user)):
    res = await ApiScanService.update_api_scan_change_status(obj.change_key, obj.status)
    return ApiResponse(data=res)  # type: ignore
