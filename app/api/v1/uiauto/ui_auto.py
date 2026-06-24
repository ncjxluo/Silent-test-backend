# -*- coding: utf-8 -*-

from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.uiauto.ui_auto_schema import (
    SendUiTaskRequest,
    SyncUiCasesRequest,
    UiAccountRequest,
    UiAccountResponse,
    UiCaseResponse,
    UiEnvRequest,
    UiEnvResponse,
)
from app.services.uiauto.ui_auto_service import UiAutoService

router = APIRouter()


@router.post("/save_env", response_model=ApiResponse)
async def save_env(obj: UiEnvRequest, current_user_key: str = Depends(get_current_user)):
    res = await UiAutoService.save_env(
        obj.env_key, obj.env_name, obj.base_url, obj.enabled
    )
    return ApiResponse(data=res)  # type: ignore


@router.get("/get_envs", response_model=ApiResponse[UiEnvResponse])
async def get_envs(env_name: str = None, current_page: int = 1, current_count: int = 30,
                   current_user_key: str = Depends(get_current_user)):
    res = await UiAutoService.get_envs(env_name, current_page, current_count)
    return ApiResponse(data=res)  # type: ignore


@router.post("/save_account", response_model=ApiResponse)
async def save_account(obj: UiAccountRequest, current_user_key: str = Depends(get_current_user)):
    res = await UiAutoService.save_account(
        obj.account_key,
        obj.env_key,
        obj.account_name,
        obj.account_role,
        obj.username_env,
        obj.password_env,
        obj.enabled
    )
    return ApiResponse(data=res)  # type: ignore


@router.get("/get_accounts", response_model=ApiResponse[UiAccountResponse])
async def get_accounts(env_key: str = None, account_name: str = None, current_page: int = 1, current_count: int = 30,
                       current_user_key: str = Depends(get_current_user)):
    res = await UiAutoService.get_accounts(env_key, account_name, current_page, current_count)
    return ApiResponse(data=res)  # type: ignore


@router.post("/sync_cases", response_model=ApiResponse)
async def sync_cases(obj: SyncUiCasesRequest, current_user_key: str = Depends(get_current_user)):
    res = await UiAutoService.sync_cases(obj.cases)
    return ApiResponse(data=res)  # type: ignore


@router.get("/get_cases", response_model=ApiResponse[UiCaseResponse])
async def get_cases(case_name: str = None, tag: str = None, current_page: int = 1, current_count: int = 30,
                    current_user_key: str = Depends(get_current_user)):
    res = await UiAutoService.get_cases(case_name, tag, current_page, current_count)
    return ApiResponse(data=res)  # type: ignore


@router.post("/send_ui_task", response_model=ApiResponse)
async def send_ui_task(obj: SendUiTaskRequest, current_user_key: str = Depends(get_current_user)):
    res = await UiAutoService.send_task(
        obj.agent_key, obj.task_name, obj.env_key, obj.account_key, obj.browser, obj.task_cases, current_user_key
    )
    return ApiResponse(data=res)  # type: ignore
