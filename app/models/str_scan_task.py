# -*- coding: utf-8 -*-
# @Time    : 2026/6/24
# @Author  : lwc
# @File    : str_scan_task.py
# @Description : 接口扫描任务表

from sqlmodel import SQLModel, Field, Index
from typing import Optional
from datetime import datetime
from sqlalchemy.dialects.mysql import TEXT
import uuid
from sqlalchemy import SMALLINT


class StrScanTask(SQLModel, table=True):

    __tablename__ = 'str_scan_task'

    id: Optional[int] = Field(default=None, primary_key=True)
    task_key: str = Field(max_length=100, index=True, default_factory=lambda: str(uuid.uuid4()), description="任务uuid")
    task_name: str = Field(max_length=100, description="任务名称")
    api_project_key: str = Field(max_length=100, index=True, description="接口项目key")
    api_branch_key: str = Field(max_length=100, index=True, description="接口分支key")
    scan_url: str = Field(sa_type=TEXT, description="扫描地址")
    status: str = Field(max_length=20, default='pending', description="任务状态")
    progress: int = Field(sa_type=SMALLINT, default=0, description="任务进度")
    creator: str = Field(max_length=100, index=True, description="创建人key")
    total_api_count: int = Field(default=0, description="扫描接口总数")
    matched_api_count: int = Field(default=0, description="匹配到本地接口数量")
    added_count: int = Field(default=0, description="新增接口数量")
    removed_count: int = Field(default=0, description="删除接口数量")
    changed_count: int = Field(default=0, description="变更接口数量")
    affected_case_count: int = Field(default=0, description="影响用例数量")
    error_message: Optional[str] = Field(sa_type=TEXT, default=None, description="错误信息")
    started_at: Optional[datetime] = Field(default=None)
    finished_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())

    __table_args__ = (
        Index("idx_scan_task_project_branch", "api_project_key", "api_branch_key", "created_at"),
    )
