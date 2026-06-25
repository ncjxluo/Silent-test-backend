# -*- coding: utf-8 -*-
# @Description : 日志中心-部署日志 API

from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.logs_center.deploy_log_schema import DeployLogsResponse
from app.services.logs_center.deploy_log_service import DeployLogService


router = APIRouter()


@router.get("/get_deploy_logs", response_model=ApiResponse[DeployLogsResponse])
async def get_deploy_logs(
    current_page: int = 1,
    current_count: int = 30,
    app_name: str = None,
    vm_name: str = None,
    start_date: str = None,
    end_date: str = None,
    fuzzy_search: str = None,
    current_user_key: str = Depends(get_current_user),
):
    logs = await DeployLogService.get_deploy_logs(
        current_page,
        current_count,
        app_name,
        vm_name,
        start_date,
        end_date,
        fuzzy_search,
    )
    return ApiResponse(data=logs)  # type: ignore
