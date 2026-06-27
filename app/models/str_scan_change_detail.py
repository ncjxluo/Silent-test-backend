# -*- coding: utf-8 -*-
# @Time    : 2026/6/24
# @Author  : lwc
# @File    : str_scan_change_detail.py
# @Description : 接口扫描变更详情表

from sqlmodel import SQLModel, Field, Index
from typing import Optional
from datetime import datetime
from sqlalchemy.dialects.mysql import TEXT


class StrScanChangeDetail(SQLModel, table=True):

    __tablename__ = 'str_scan_change_detail'

    id: Optional[int] = Field(default=None, primary_key=True)
    task_key: str = Field(max_length=100, index=True, description="任务uuid")
    change_key: str = Field(max_length=100, index=True, description="变更uuid")
    section: str = Field(max_length=20, description="变更分区")
    detail_type: str = Field(max_length=50, description="变更细项类型")
    label: str = Field(max_length=50, description="前端展示标签")
    field_path: Optional[str] = Field(max_length=500, default=None, description="字段路径")
    old_value: Optional[str] = Field(sa_type=TEXT, default=None)
    new_value: Optional[str] = Field(sa_type=TEXT, default=None)
    reason: str = Field(sa_type=TEXT, description="原因说明")
    risk_level: str = Field(max_length=20, default='low', description="风险等级")
    sort_no: int = Field(default=0, description="排序")
    created_at: datetime = Field(default_factory=lambda: datetime.now())

    __table_args__ = (
        Index("idx_scan_change_detail_change_sort", "change_key", "sort_no"),
        Index("idx_scan_change_detail_task_change", "task_key", "change_key"),
    )
