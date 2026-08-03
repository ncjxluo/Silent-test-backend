# -*- coding: utf-8 -*-
# @Time    : 2026/5/14 18:13
# @Author  : lwc
# @File    : llm.py
# @Description : 大模型的配置接口

from fastapi import APIRouter, Depends
from app.core.dependencies import get_current_user
from app.schemas.base import ApiResponse
from app.schemas.systems.llm_schema import LLMRequest,DelLlmRequest,LlmResponse
from app.services.systems.llms_services import LlmService

router = APIRouter()

@router.get("/get_llms",response_model=ApiResponse[LlmResponse])
async def get_llms(current_user_key: str = Depends(get_current_user)):
    dept_res = await LlmService.get_all_llm(current_user_key)
    return ApiResponse(data=dept_res) # type: ignore


@router.post("/addition_llm",response_model=ApiResponse)
async def addition_llm(llm:LLMRequest, current_user_key: str = Depends(get_current_user)):
    res = await LlmService.addition_llm(llm.llm_name, llm.llm_info, current_user_key, llm.is_enable, llm.is_default)
    return ApiResponse(data=res) # type: ignore


@router.post("/del_llm",response_model=ApiResponse)
async def del_llm(llm:DelLlmRequest, current_user_key: str = Depends(get_current_user)):
    res = await LlmService.del_llm(llm.llm_key, current_user_key)
    return ApiResponse(data=res) # type: ignore
