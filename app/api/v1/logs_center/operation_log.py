# -*- coding: utf-8 -*-
# @Description : 日志中心-操作日志 API

from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.logs_center.operation_log_schema import OperationLogsResponse
from app.services.logs_center.operation_log_service import OperationLogService


router = APIRouter()


@router.get("/get_operation_logs", response_model=ApiResponse[OperationLogsResponse])
async def get_operation_logs(
    current_page: int = 1,
    current_count: int = 30,
    fuzzy_search: str = None,
    current_user_key: str = Depends(get_current_user),
):
    logs = await OperationLogService.get_operation_logs(current_page, current_count, fuzzy_search)
    return ApiResponse(data=logs)  # type: ignore
