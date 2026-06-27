# -*- coding: utf-8 -*-
# @Time    : 2026/6/24
# @Author  : lwc
# @File    : str_scan_change.py
# @Description : 接口扫描变更表

from sqlmodel import SQLModel, Field, Index
from typing import Optional
from datetime import datetime
from sqlalchemy.dialects.mysql import LONGTEXT, TEXT
import uuid


class StrScanChange(SQLModel, table=True):

    __tablename__ = 'str_scan_change'

    id: Optional[int] = Field(default=None, primary_key=True)
    change_key: str = Field(max_length=100, index=True, default_factory=lambda: str(uuid.uuid4()), description="变更uuid")
    task_key: str = Field(max_length=100, index=True, description="任务uuid")
    api_project_key: str = Field(max_length=100, index=True, description="接口项目key")
    api_branch_key: str = Field(max_length=100, index=True, description="接口分支key")
    doc_key: Optional[str] = Field(max_length=100, default=None, description="本地文档key")
    label: str = Field(max_length=400, description="前端展示标题")
    change_type: str = Field(max_length=30, description="变更类型")
    status: str = Field(max_length=20, default='pending', description="处理状态")
    risk_level: str = Field(max_length=20, default='low', description="风险等级")
    match_type: str = Field(max_length=30, description="匹配方式")
    doc_name_old: Optional[str] = Field(max_length=200, default=None)
    doc_name_new: Optional[str] = Field(max_length=200, default=None)
    doc_path_old: Optional[str] = Field(max_length=300, default=None)
    doc_path_new: Optional[str] = Field(max_length=300, default=None)
    doc_method_old: Optional[str] = Field(max_length=20, default=None)
    doc_method_new: Optional[str] = Field(max_length=20, default=None)
    operation_id_old: Optional[str] = Field(max_length=500, default=None)
    operation_id_new: Optional[str] = Field(max_length=500, default=None)
    old_snapshot: Optional[str] = Field(sa_type=LONGTEXT, default=None, description="旧版本快照")
    new_snapshot: Optional[str] = Field(sa_type=LONGTEXT, default=None, description="新版本快照")
    affected_case_count: int = Field(default=0, description="影响用例数量")
    change_summary: Optional[str] = Field(sa_type=TEXT, default=None, description="变更概述")
    created_at: datetime = Field(default_factory=lambda: datetime.now())

    __table_args__ = (
        Index("idx_scan_change_task_type", "task_key", "change_type"),
        Index("idx_scan_change_project_branch", "api_project_key", "api_branch_key"),
    )
