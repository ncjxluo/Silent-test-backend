# -*- coding: utf-8 -*-
# @Description : Agent 访问令牌表

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Column, String
from sqlmodel import Field, SQLModel


class StrAgentToken(SQLModel, table=True):
    __tablename__ = "str_agent_token"

    id: Optional[int] = Field(default=None, primary_key=True)
    token_key: str = Field(
        max_length=100,
        index=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="Agent Token uuid",
    )
    user_key: str = Field(max_length=100, index=True, description="所属用户")
    token_name: str = Field(max_length=100, default="Agent Token", description="Token 名称")
    token_prefix: str = Field(max_length=30, default="", description="Token 前缀")
    token_suffix: str = Field(max_length=20, default="", description="Token 后缀")
    token_hash: str = Field(
        sa_column=Column(String(128), unique=True, index=True),
        description="Token hash",
    )
    expires_at: Optional[datetime] = Field(default=None, index=True, description="过期时间，空表示永久")
    enabled: int = Field(default=1, index=True, description="是否启用，1=启用 0=撤销")
    last_used_at: Optional[datetime] = Field(default=None, description="最后使用时间")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
