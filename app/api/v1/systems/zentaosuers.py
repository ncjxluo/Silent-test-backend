# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 11:33
# @Author  : lwc
# @File    : zentaosuers.py
# @Description :

from fastapi import APIRouter, Depends
from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.systems.zentao_user import ZentaoUsersResponse, ZentaoUserRequest
from app.services.systems.zentaousers_services import ZentaoUserService


router = APIRouter()

@router.get("/get_zentao_user",response_model=ApiResponse[ZentaoUsersResponse])
async def get_zentao_user():
    zentaouser_res = await ZentaoUserService.get_zentao_user()
    return ApiResponse(data=zentaouser_res) # type: ignore


@router.post("/addition_zentaouser",response_model=ApiResponse)
async def addition_zentaouser(zentao_user:ZentaoUserRequest, current_user_key: str = Depends(get_current_user)):
    res = await ZentaoUserService.addition_zentao_user(current_user_key, zentao_user.zentao_username, zentao_user.zentao_password)
    return ApiResponse(data=res) # type: ignore


@router.post("/del_zentaouser",response_model=ApiResponse)
async def del_zentaouser(current_user_key: str = Depends(get_current_user)):
    res = await ZentaoUserService.del_zentao_user(current_user_key)
    return ApiResponse(data=res) # type: ignore