# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 11:34
# @Author  : lwc
# @File    : zentao_user.py
# @Description :
from pydantic import BaseModel
from typing import Optional,Dict,List,Union
from datetime import datetime
from app.schemas.base_res_model import BaseResponseModel


class ZentaoUserItemResponse(BaseResponseModel):

    user_key: Optional[str]
    username: Optional[str]
    zentao_username: Optional[str]
    zentao_password: Optional[str]
    created_at: Optional[datetime]


class ZentaoUsersResponse(BaseModel):

    zentao_users: List[ZentaoUserItemResponse]


class ZentaoUserRequest(BaseModel):
    zentao_username: str
    zentao_password: str