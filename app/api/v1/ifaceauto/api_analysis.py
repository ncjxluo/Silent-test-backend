# -*- coding: utf-8 -*-

from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.ifaceauto.api_analysis_schema import (
    AnalysisCaseDetailResponse,
    AnalysisTaskCasesResponse,
    AnalysisTaskItemResponse,
    AnalysisTaskLogsResponse,
    AnalysisTaskOverviewResponse,
    CreateAnalysisTaskRequest,
)
from app.services.ifaceauto.api_analysis_service import ApiAnalysisService

router = APIRouter()


@router.post("/create_api_analysis_task", response_model=ApiResponse[AnalysisTaskItemResponse])
async def create_api_analysis_task(obj: CreateAnalysisTaskRequest, current_user_key: str = Depends(get_current_user)):
    task = await ApiAnalysisService.create_analysis_task(
        obj.suite_key, obj.plan_key, obj.plan_name, current_user_key, obj.llm_key
    )
    return ApiResponse(data=task)  # type: ignore


@router.get("/get_latest_api_analysis_task", response_model=ApiResponse[AnalysisTaskItemResponse | None])
async def get_latest_api_analysis_task(suite_key: str, plan_key: str, current_user_key: str = Depends(get_current_user)):
    task = await ApiAnalysisService.get_latest_task(suite_key, plan_key)
    return ApiResponse(data=task)  # type: ignore


@router.get("/get_api_analysis_task_overview", response_model=ApiResponse[AnalysisTaskOverviewResponse])
async def get_api_analysis_task_overview(task_id: int, current_user_key: str = Depends(get_current_user)):
    data = await ApiAnalysisService.get_task_overview(task_id)
    return ApiResponse(data=data)  # type: ignore


@router.get("/get_api_analysis_task_logs", response_model=ApiResponse[AnalysisTaskLogsResponse])
async def get_api_analysis_task_logs(task_id: int, current_user_key: str = Depends(get_current_user)):
    data = await ApiAnalysisService.get_task_logs(task_id)
    return ApiResponse(data=data)  # type: ignore


@router.get("/get_api_analysis_task_cases", response_model=ApiResponse[AnalysisTaskCasesResponse])
async def get_api_analysis_task_cases(
    task_id: int,
    current_page: int = 1,
    current_count: int = 20,
    case_key: str | None = None,
    analysis_status: str | None = None,
    failure_category: str | None = None,
    current_user_key: str = Depends(get_current_user),
):
    data = await ApiAnalysisService.get_task_cases(
        task_id, current_page, current_count, case_key, analysis_status, failure_category
    )
    return ApiResponse(data=data)  # type: ignore


@router.get("/get_api_analysis_case_detail", response_model=ApiResponse[AnalysisCaseDetailResponse | None])
async def get_api_analysis_case_detail(
    case_key: str,
    suite_key: str | None = None,
    plan_key: str | None = None,
    current_user_key: str = Depends(get_current_user),
):
    data = await ApiAnalysisService.get_case_analysis_detail(case_key, suite_key, plan_key)
    return ApiResponse(data=data)  # type: ignore
