# -*- coding: utf-8 -*-
# @Description : AI 写接口用例会话表

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, TEXT
from sqlmodel import Field, SQLModel


class StrAiCaseSession(SQLModel, table=True):
    __tablename__ = "str_ai_case_session"

    id: Optional[int] = Field(default=None, primary_key=True)
    session_key: str = Field(
        max_length=100,
        index=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="AI 写用例会话 key",
    )
    user_key: str = Field(max_length=100, index=True, description="创建用户")
    case_project_key: str = Field(max_length=100, index=True, description="用例项目 key")
    case_branch_key: str = Field(max_length=100, index=True, description="用例分支 key")
    case_folder_key: Optional[str] = Field(max_length=100, default=None, index=True, description="用例目录 key")
    api_project_key: str = Field(max_length=100, index=True, description="接口文档项目 key")
    api_branch_key: str = Field(max_length=100, index=True, description="接口文档分支 key")
    target_name: Optional[str] = Field(max_length=200, default="", description="目标功能/场景名称")
    target_description: Optional[str] = Field(default="", sa_type=TEXT, description="目标补充描述")
    status: str = Field(max_length=30, default="created", index=True, description="会话状态")
    skeleton_json: Optional[dict] = Field(default=None, sa_type=JSON, description="Agent 提交的骨架")
    validation_result_json: Optional[dict] = Field(default=None, sa_type=JSON, description="骨架校验结果")
    applied_case_key: Optional[str] = Field(max_length=100, default=None, description="应用后的用例 key")
    expires_at: Optional[datetime] = Field(default=None, index=True, description="过期时间")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
