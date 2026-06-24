# -*- coding: utf-8 -*-
# @Time    : 2026/5/15 16:18
# @Author  : lwc
# @File    : ai_schema.py
# @Description :
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from app.schemas.base_res_model import BaseResponseModel


class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    model: str
    messages: List[dict]
    stream: bool = True  # 默认流式
    files_list: Optional[List] = None


class AiMarkToCaseRequest(BaseModel):
    model: str
    messages: str
    system_prompt: str