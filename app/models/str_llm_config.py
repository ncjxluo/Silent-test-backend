# -*- coding: utf-8 -*-
# @Time    : 2026/5/14 18:10
# @Author  : lwc
# @File    : str_llm_config.py
# @Description : 大模型的配置

from sqlmodel import SQLModel, Field
from typing import Optional
from datetime import datetime
from sqlalchemy.dialects.mysql import TEXT
import uuid
from sqlalchemy import SMALLINT

class StrLlmConfig(SQLModel, table=True):

    __tablename__ = 'str_llm_config'

    llm_key:str = Field(max_length=100, primary_key=True, default_factory=lambda: str(uuid.uuid4()), description="大模型的key")
    llm_name: str = Field(max_length=100, index=True, description="大模型的名字")
    llm_info: str = Field(max_length=1000, default='', description="大模型的配置信息")
    user_key: str = Field(max_length=100, index=True, description="用户的uuid")
    is_enable: int = Field(sa_type=SMALLINT, default=1, description="是否启用,1=是 0=否")
    is_default: int = Field(sa_type=SMALLINT, default=0, description="是否默认模型,1=是 0=否")
    is_delete: int = Field(sa_type=SMALLINT, default=0, description="是否删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
