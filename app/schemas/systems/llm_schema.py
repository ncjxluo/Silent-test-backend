# -*- coding: utf-8 -*-
# @Time    : 2026/5/14 18:15
# @Author  : lwc
# @File    : llm_service.py
# @Description :

from pydantic import BaseModel
from typing import Optional,Dict,List,Union
from datetime import datetime
from app.schemas.base_res_model import BaseResponseModel


class LLMRequest(BaseModel):
    llm_name: str
    llm_info: str
    is_enable: int
    is_default: int = 0


class DelLlmRequest(BaseModel):
    llm_key: str


class LLmItemResponse(BaseResponseModel):

    llm_key: Optional[str]
    llm_name: Optional[str]
    llm_info: Optional[str]
    user_key: Optional[str]
    nickname: Optional[str]
    is_enable: Optional[int]
    is_default: Optional[int]
    created_at: Optional[datetime]


class LlmResponse(BaseModel):

    llms: List[LLmItemResponse]
