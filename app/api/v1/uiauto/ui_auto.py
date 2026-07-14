# -*- coding: utf-8 -*-
# @Time    : 2026/7/14
# @Author  : Codex
# @File    : ui_auto.py
# @Description : UI 自动化/语义任务接口

from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.uiauto.ui_auto_schema import (
    CreateSemanticTaskRequest,
    DeleteSemanticTaskRequest,
    SemanticSnapshotListResponse,
    SemanticTaskDetailResponse,
    SemanticTaskListResponse,
    SemanticTaskLogsResponse,
)
from app.services.uiauto.ui_auto_service import UiAutoService

router = APIRouter()


@router.post("/semantic_task/create", response_model=ApiResponse)
async def create_semantic_task(obj: CreateSemanticTaskRequest, current_user_key: str = Depends(get_current_user)):
    res = await UiAutoService.create_semantic_task(obj.model_dump(), current_user_key)
    return ApiResponse(data=res)  # type: ignore


@router.get("/semantic_task/list", response_model=ApiResponse[SemanticTaskListResponse])
async def get_semantic_task_list(current_user_key: str = Depends(get_current_user)):
    res = await UiAutoService.get_semantic_tasks()
    return ApiResponse(data=res)  # type: ignore


@router.get("/semantic_task/detail", response_model=ApiResponse[SemanticTaskDetailResponse])
async def get_semantic_task_detail(semantic_task_key: str, current_user_key: str = Depends(get_current_user)):
    res = await UiAutoService.get_semantic_task_detail(semantic_task_key)
    return ApiResponse(data=res)  # type: ignore


@router.get("/semantic_task/logs", response_model=ApiResponse[SemanticTaskLogsResponse])
async def get_semantic_task_logs(semantic_task_key: str, current_user_key: str = Depends(get_current_user)):
    res = await UiAutoService.get_semantic_task_logs(semantic_task_key)
    return ApiResponse(data=res)  # type: ignore


@router.post("/semantic_task/delete", response_model=ApiResponse)
async def delete_semantic_task(obj: DeleteSemanticTaskRequest, current_user_key: str = Depends(get_current_user)):
    res = await UiAutoService.delete_semantic_task(obj.semantic_task_key, current_user_key)
    return ApiResponse(data=res)  # type: ignore


@router.get("/semantic_snapshot/list", response_model=ApiResponse[SemanticSnapshotListResponse])
async def get_semantic_snapshot_list(current_user_key: str = Depends(get_current_user)):
    res = await UiAutoService.get_semantic_snapshots()
    return ApiResponse(data=res)  # type: ignore


@router.get("/semantic_snapshot/detail", response_model=ApiResponse)
async def get_semantic_snapshot_detail(semantic_snapshot_key: str, current_user_key: str = Depends(get_current_user)):
    res = await UiAutoService.get_semantic_snapshot_detail(semantic_snapshot_key)
    return ApiResponse(data=res)  # type: ignore


@router.get("/semantic_snapshot/history", response_model=ApiResponse[SemanticSnapshotListResponse])
async def get_semantic_snapshot_history(semantic_snapshot_key: str, current_user_key: str = Depends(get_current_user)):
    res = await UiAutoService.get_semantic_snapshot_history(semantic_snapshot_key)
    return ApiResponse(data=res)  # type: ignore
