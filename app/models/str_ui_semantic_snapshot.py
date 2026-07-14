# -*- coding: utf-8 -*-
# @Time    : 2026/7/14
# @Author  : Codex
# @File    : str_ui_semantic_snapshot.py
# @Description : UI 语义页面快照表

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import SMALLINT, Index
from sqlalchemy.dialects.mysql import TEXT
from sqlmodel import Field, SQLModel


class StrUiSemanticSnapshot(SQLModel, table=True):
    __tablename__ = "str_ui_semantic_snapshot"
    __table_args__ = (
        Index("idx_ui_semantic_snapshot_space", "funct_project_key", "funct_branch_key", "page_route"),
        Index("idx_ui_semantic_snapshot_latest", "funct_project_key", "funct_branch_key", "page_route", "is_latest"),
        Index("idx_ui_semantic_snapshot_task", "semantic_task_key", "created_at"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    semantic_snapshot_key: str = Field(
        max_length=100,
        index=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="页面快照key",
    )
    semantic_task_key: str = Field(max_length=100, index=True, description="来源任务key")
    funct_project_key: str = Field(max_length=100, index=True, description="功能项目key")
    funct_branch_key: str = Field(max_length=100, index=True, description="功能分支key")

    page_name: Optional[str] = Field(max_length=255, default="", description="页面名称")
    page_route: Optional[str] = Field(sa_type=TEXT, default="", description="页面路由")
    page_url: Optional[str] = Field(sa_type=TEXT, default="", description="页面URL")
    page_title: Optional[str] = Field(sa_type=TEXT, default="", description="页面标题")
    screenshot_path: Optional[str] = Field(sa_type=TEXT, default="", description="截图地址")

    semantic_tree_json: Optional[str] = Field(sa_type=TEXT, default="{}", description="语义树JSON")
    accessibility_tree_json: Optional[str] = Field(sa_type=TEXT, default="{}", description="辅助树JSON")
    raw_snapshot_json: Optional[str] = Field(sa_type=TEXT, default="{}", description="原始快照JSON")

    is_latest: int = Field(sa_type=SMALLINT, default=1, description="是否最新,1=是 0=否")
    created_by: Optional[str] = Field(max_length=100, default=None, description="创建人")
    is_delete: int = Field(sa_type=SMALLINT, default=0, index=True, description="软删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
