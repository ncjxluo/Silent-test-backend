# -*- coding: utf-8 -*-
# @Time    : 2026/7/6
# @Author  : codex
# @File    : api_record.py
# @Description : 接口录制相关API

from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.ifaceauto.api_record_schema import (
    AgentBindRecordSessionRequest,
    AgentBindRecordSessionResponse,
    AgentUploadRecordRequestsRequest,
    AgentUploadRecordRequestsResponse,
    ApplyRecordSessionRequest,
    ApplyRecordSessionResponse,
    FinishRecordSessionRequest,
    RecordSessionDetailResponse,
    SaveRecordRequestsRequest,
    StartRecordSessionRequest,
    WriteRecordRequestApplyRequest,
    WriteRecordRequestApplyResponse,
)
from app.services.ifaceauto.api_record_service import ApiRecordService

router = APIRouter()


@router.post("/start_record_session", response_model=ApiResponse)
async def start_record_session(
    obj: StartRecordSessionRequest,
    current_user_key: str = Depends(get_current_user),
):
    res = await ApiRecordService.start_record_session(
        obj.case_project_key,
        obj.case_branch_key,
        obj.api_project_key,
        obj.api_branch_key,
        obj.env_key,
        obj.env_url,
        obj.whitelist_hosts,
        current_user_key,
    )
    return ApiResponse(data=res)  # type: ignore


@router.post("/save_record_requests", response_model=ApiResponse)
async def save_record_requests(
    obj: SaveRecordRequestsRequest,
    current_user_key: str = Depends(get_current_user),
):
    res = await ApiRecordService.save_record_requests(
        obj.session_key,
        [item.model_dump() for item in obj.requests],
    )
    return ApiResponse(data=res)  # type: ignore


@router.post("/agent_bind_record_session", response_model=ApiResponse)
async def agent_bind_record_session(obj: AgentBindRecordSessionRequest):
    res = await ApiRecordService.agent_bind_record_session(obj.capture_token)
    return ApiResponse(data=res)  # type: ignore


@router.post("/agent_upload_record_requests", response_model=ApiResponse)
async def agent_upload_record_requests(obj: AgentUploadRecordRequestsRequest):
    res = await ApiRecordService.agent_upload_record_requests(
        obj.capture_token,
        [item.model_dump() for item in obj.requests],
    )
    return ApiResponse(data=res)  # type: ignore


@router.post("/finish_record_session", response_model=ApiResponse)
async def finish_record_session(
    obj: FinishRecordSessionRequest,
    current_user_key: str = Depends(get_current_user),
):
    res = await ApiRecordService.finish_record_session(obj.session_key, current_user_key)
    return ApiResponse(data=res)  # type: ignore


@router.get("/get_record_session_detail", response_model=ApiResponse[RecordSessionDetailResponse])
async def get_record_session_detail(
    session_key: str,
    current_user_key: str = Depends(get_current_user),
):
    res = await ApiRecordService.get_record_session_detail(session_key, current_user_key)
    return ApiResponse(data=res.get("detail"))  # type: ignore


@router.post("/apply_record_session", response_model=ApiResponse[ApplyRecordSessionResponse])
async def apply_record_session(
    obj: ApplyRecordSessionRequest,
    current_user_key: str = Depends(get_current_user),
):
    res = await ApiRecordService.apply_record_session(
        obj.session_key,
        [item.model_dump() for item in obj.requests],
        current_user_key,
    )
    return ApiResponse(data=res)  # type: ignore


@router.post("/write_record_request_to_doc", response_model=ApiResponse[WriteRecordRequestApplyResponse])
async def write_record_request_to_doc(
    obj: WriteRecordRequestApplyRequest,
    current_user_key: str = Depends(get_current_user),
):
    res = await ApiRecordService.write_record_request_to_doc(
        obj.session_key,
        obj.request.model_dump(),
        current_user_key,
    )
    return ApiResponse(data=res)  # type: ignore
