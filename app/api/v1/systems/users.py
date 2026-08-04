# -*- coding: utf-8 -*-
# @Time    : 2025/12/4 14:41
# @Author  : lwc
# @File    : users.py
# @Description :

from fastapi import APIRouter, Depends
from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.services.systems.users_services import UserService
from app.schemas.systems.users import UsersResponse,UserRequest,EditUserRequest,DelUserRequest,StatisticsInfoResponse,ChangePasswordRequest
from app.schemas.systems.agent_token import (
    AgentTokenListResponse,
    CreateAgentTokenRequest,
    CreateAgentTokenResponse,
    RevokeAgentTokenRequest,
)
from app.services.systems.agent_token_service import AgentTokenService
from app.utils.str_operation_decorator import log_operation


router = APIRouter()

@router.get("/get_users",response_model=ApiResponse[UsersResponse])
async def get_users(current_user_key: str = Depends(get_current_user), current_page:int = 1, current_count:int = 30, i_type:int = 0, fuzzy_search:str = None):
    users_res = await UserService.get_all_users(current_user_key, current_page, current_count, i_type, fuzzy_search)
    return ApiResponse(data=users_res) # type: ignore


@router.post("/addition_user",response_model=ApiResponse)
@log_operation(module="用户管理", operation="新增", content="新增用户")
async def addition_dept(user:UserRequest, current_user_key: str = Depends(get_current_user)):
    res = await UserService.addition_user(user.username, user.nickname, user.email, user.phone, user.status, user.dept_key, user.role_key)
    return ApiResponse(data=res) # type: ignore

@router.post("/edit_user",response_model=ApiResponse)
@log_operation(module="用户管理", operation="修改", content="修改用户")
async def edit_user(user:EditUserRequest, current_user_key: str = Depends(get_current_user)):
    res = await UserService.edit_user(user.user_key, user.username, user.nickname, user.email, user.phone, user.status, user.dept_key, user.role_key)
    return ApiResponse(data=res) # type: ignore

@router.post("/del_user",response_model=ApiResponse)
@log_operation(module="用户管理", operation="删除", content="删除用户")
async def del_dept(user:DelUserRequest, current_user_key: str = Depends(get_current_user)):
    print(user.user_key)
    res = await UserService.del_user(user.user_key)
    return ApiResponse(data=res) # type: ignore

@router.post("/change_password",response_model=ApiResponse)
async def change_password(obj:ChangePasswordRequest, current_user_key: str = Depends(get_current_user)):
    res = await UserService.change_password(current_user_key, obj.old_password, obj.new_password)
    return ApiResponse(data=res) # type: ignore

@router.get("/get_user_statistic",response_model=ApiResponse[StatisticsInfoResponse])
async def get_user_statistic(current_user_key: str = Depends(get_current_user)):
    print('进来了')
    info = await UserService.get_user_statistic()
    return ApiResponse(data=info) # type: ignore


@router.post("/agent-token/create", response_model=ApiResponse[CreateAgentTokenResponse])
async def create_agent_token(obj: CreateAgentTokenRequest, current_user_key: str = Depends(get_current_user)):
    res = await AgentTokenService.create_token(current_user_key, obj.token_name, obj.expires_in)
    return ApiResponse(data=res)  # type: ignore


@router.get("/agent-token/list", response_model=ApiResponse[AgentTokenListResponse])
async def list_agent_tokens(current_user_key: str = Depends(get_current_user)):
    res = await AgentTokenService.list_tokens(current_user_key)
    return ApiResponse(data=res)  # type: ignore


@router.post("/agent-token/revoke", response_model=ApiResponse)
async def revoke_agent_token(obj: RevokeAgentTokenRequest, current_user_key: str = Depends(get_current_user)):
    res = await AgentTokenService.revoke_token(current_user_key, obj.token_key)
    return ApiResponse(data=res)  # type: ignore
