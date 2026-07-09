# -*- coding: utf-8 -*-
# @Time    : 2026/7/6
# @Author  : codex
# @File    : str_api_record_session.py
# @Description : 接口录制会话表

from sqlmodel import SQLModel, Field, Index
from typing import Optional
from datetime import datetime
from sqlalchemy.dialects.mysql import TEXT
from sqlalchemy import SMALLINT
import uuid


class StrApiRecordSession(SQLModel, table=True):

    __tablename__ = 'str_api_record_session'

    id: Optional[int] = Field(default=None, primary_key=True)
    session_key: str = Field(max_length=100, index=True, default_factory=lambda: str(uuid.uuid4()))
    case_project_key: str = Field(max_length=100, index=True, description="用例项目key")
    case_branch_key: str = Field(max_length=100, index=True, description="用例分支key")
    api_project_key: str = Field(max_length=100, index=True, description="接口项目key")
    api_branch_key: str = Field(max_length=100, index=True, description="接口分支key")
    env_key: Optional[str] = Field(max_length=100, default=None, description="目标环境key")
    env_url: Optional[str] = Field(sa_type=TEXT, default=None, description="目标环境url")
    whitelist_hosts: Optional[str] = Field(sa_type=TEXT, default=None, description="白名单域名/baseUrl")
    capture_token: str = Field(max_length=100, index=True, default_factory=lambda: str(uuid.uuid4()), description="agent绑定token")
    status: str = Field(max_length=20, default="recording", description="录制状态")
    result_json: Optional[str] = Field(sa_type=TEXT, default=None, description="勾选/应用结果")
    error_message: Optional[str] = Field(sa_type=TEXT, default=None, description="错误信息")
    creator: str = Field(max_length=100, index=True, description="创建人key")
    started_at: datetime = Field(default_factory=lambda: datetime.now())
    finished_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())

    __table_args__ = (
        Index("idx_api_record_session_case_branch", "case_project_key", "case_branch_key", "created_at"),
        Index("idx_api_record_session_api_branch", "api_project_key", "api_branch_key", "created_at"),
    )
