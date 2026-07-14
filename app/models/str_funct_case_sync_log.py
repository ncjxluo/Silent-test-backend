# -*- coding: utf-8 -*-
# @File    : str_funct_case_sync_log.py
# @Description : 功能用例同步任务日志
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Index, SMALLINT, TEXT
from sqlmodel import Field, SQLModel


class StrFunctCaseSyncLog(SQLModel, table=True):
    """功能用例同步任务日志。

    一条记录表示一次同步动作，可用于记录：
    1. STR 用例内容推送到禅道
    2. 禅道执行结果同步回 STR
    """

    __tablename__ = "str_funct_case_sync_log"
    __table_args__ = (
        Index("idx_funct_sync_log_branch", "funct_project_key", "funct_branch_key"),
        Index("idx_funct_sync_log_type_status", "sync_type", "status"),
        Index("idx_funct_sync_log_created_at", "created_at"),
    )

    sync_log_key: str = Field(
        max_length=100,
        primary_key=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="同步日志key",
    )
    funct_project_key: str = Field(max_length=100, index=True, description="项目key")
    funct_branch_key: str = Field(max_length=100, index=True, description="分支key")
    funct_folder_key: Optional[str] = Field(max_length=100, default=None, index=True, description="模块key, 分支级同步时可为空")

    sync_type: str = Field(max_length=50, index=True, description="同步类型: case_content|execution_status")
    sync_scope: str = Field(max_length=50, default="branch", description="同步范围: single_case|folder|branch|manual_cases")
    trigger_source: str = Field(max_length=50, default="page", description="触发来源: page|mcp|agent|system")
    trigger_action: Optional[str] = Field(max_length=50, default=None, description="触发动作: save_final|manual_sync|scheduled_sync")

    total_count: int = Field(default=0, description="总数")
    success_count: int = Field(default=0, description="成功数")
    fail_count: int = Field(default=0, description="失败数")
    skip_count: int = Field(default=0, description="跳过数")

    status: str = Field(max_length=50, default="running", index=True, description="任务状态: running|success|partial_success|failed")
    message: Optional[str] = Field(default=None, sa_type=TEXT, description="任务摘要")

    started_at: datetime = Field(default_factory=lambda: datetime.now(), description="开始时间")
    finished_at: Optional[datetime] = Field(default=None, description="结束时间")

    created_by: Optional[str] = Field(max_length=100, default=None, description="触发人")
    is_delete: int = Field(sa_type=SMALLINT, default=0, index=True, description="技术软删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
