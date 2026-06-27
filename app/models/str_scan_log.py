# -*- coding: utf-8 -*-
# @Time    : 2026/6/24
# @Author  : lwc
# @File    : str_scan_log.py
# @Description : 接口扫描日志表

from sqlmodel import SQLModel, Field, Index
from typing import Optional
from datetime import datetime
from sqlalchemy.dialects.mysql import TEXT


class StrScanLog(SQLModel, table=True):

    __tablename__ = 'str_scan_log'

    id: Optional[int] = Field(default=None, primary_key=True)
    task_key: str = Field(max_length=100, index=True, description="任务uuid")
    log_level: str = Field(max_length=20, default='info', description="日志等级")
    content: str = Field(sa_type=TEXT, description="日志内容")
    created_at: datetime = Field(default_factory=lambda: datetime.now())

    __table_args__ = (
        Index("idx_scan_log_task_created", "task_key", "created_at"),
    )
