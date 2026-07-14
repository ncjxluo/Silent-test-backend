# -*- coding: utf-8 -*-
# @Time    : 2026/7/14
# @Author  : Codex
# @File    : str_ui_semantic_task_log.py
# @Description : UI 语义扫描任务日志表

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Index
from sqlalchemy.dialects.mysql import TEXT
from sqlmodel import Field, SQLModel


class StrUiSemanticTaskLog(SQLModel, table=True):
    __tablename__ = "str_ui_semantic_task_log"
    __table_args__ = (
        Index("idx_ui_semantic_task_log_task", "semantic_task_key", "created_at"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    task_log_key: str = Field(
        max_length=100,
        index=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="任务日志key",
    )
    semantic_task_key: str = Field(max_length=100, index=True, description="任务key")
    stage: Optional[str] = Field(max_length=100, default="", description="日志阶段")
    page_name: Optional[str] = Field(max_length=255, default="", description="页面名称")
    page_route: Optional[str] = Field(sa_type=TEXT, default="", description="页面路由")
    log_level: str = Field(max_length=20, default="info", description="日志等级")
    message: str = Field(sa_type=TEXT, description="日志内容")
    detail_json: Optional[str] = Field(sa_type=TEXT, default="", description="日志详情JSON")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
