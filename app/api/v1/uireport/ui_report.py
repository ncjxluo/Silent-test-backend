# -*- coding: utf-8 -*-

import os
import uuid

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.uireport.ui_report_schema import (
    UiCasesResponse,
    UiPlansResponse,
    UiRunnerResult,
    UiSuitesResponse,
)
from app.services.uireport.ui_report_service import UiReportService
from app.utils.helper import get_storage_ui_report_path

router = APIRouter()


@router.get("/get_ui_all_reports", response_model=ApiResponse[UiSuitesResponse])
async def get_ui_all_reports(current_user_key: str = Depends(get_current_user)):
    res = await UiReportService.get_suites()
    return ApiResponse(data=res)  # type: ignore


@router.get("/get_ui_all_plans", response_model=ApiResponse[UiPlansResponse])
async def get_ui_all_plans(suite_key: str, current_page: int = 1, current_count: int = 30,
                           plan_name: str = None, current_user_key: str = Depends(get_current_user)):
    res = await UiReportService.get_plans(suite_key, current_page, current_count, plan_name)
    return ApiResponse(data=res)  # type: ignore


@router.get("/get_ui_all_cases", response_model=ApiResponse[UiCasesResponse])
async def get_ui_all_cases(suite_key: str, plan_key: str, current_page: int = 1, current_count: int = 30,
                           status: str = None, current_user_key: str = Depends(get_current_user)):
    res = await UiReportService.get_cases(suite_key, plan_key, current_page, current_count, status)
    return ApiResponse(data=res)  # type: ignore


@router.post("/submit_agent_result", response_model=ApiResponse)
async def submit_agent_result(obj: UiRunnerResult):
    res = await UiReportService.submit_runner_result(obj)
    return ApiResponse(data=res)  # type: ignore


@router.post("/upload_artifact", response_model=ApiResponse)
async def upload_artifact(
    suite_key: str = Form(...),
    plan_key: str = Form(...),
    artifact_type: str = Form(...),
    file: UploadFile = File(...)
):
    suffix = os.path.splitext(file.filename or "")[1]
    safe_name = f"{artifact_type}_{uuid.uuid4().hex}{suffix}"
    storage_dir = os.path.join(get_storage_ui_report_path(), suite_key, plan_key)
    os.makedirs(storage_dir, exist_ok=True)
    storage_path = os.path.join(storage_dir, safe_name)
    with open(storage_path, "wb") as f:
        while chunk := await file.read(1024 * 1024):
            f.write(chunk)
    return ApiResponse(data={
        "url": f"/static/ui_reports/{suite_key}/{plan_key}/{safe_name}",
        "path": storage_path
    })  # type: ignore

