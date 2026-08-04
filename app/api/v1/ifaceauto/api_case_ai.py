# -*- coding: utf-8 -*-
# @Description : AI 写接口用例会话 API

from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.ifaceauto.api_case_ai_schema import CreateAiCaseSessionRequest
from app.services.ifaceauto.api_case_ai_service import ApiCaseAiService

router = APIRouter()


@router.post("/start_session", response_model=ApiResponse)
async def start_ai_case_session(obj: CreateAiCaseSessionRequest, current_user_key: str = Depends(get_current_user)):
    res = await ApiCaseAiService.create_session(
        current_user_key,
        obj.case_project_key,
        obj.case_branch_key,
        obj.case_folder_key,
        obj.target_name,
        obj.target_description,
        obj.expires_in,
    )
    return ApiResponse(data=res)  # type: ignore


@router.get("/session_detail", response_model=ApiResponse)
async def get_ai_case_session_detail(session_key: str, current_user_key: str = Depends(get_current_user)):
    res = await ApiCaseAiService.get_session(current_user_key, session_key)
    return ApiResponse(data=res)  # type: ignore
