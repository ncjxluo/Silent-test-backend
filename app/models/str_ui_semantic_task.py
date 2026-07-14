# -*- coding: utf-8 -*-
# @Time    : 2026/7/14
# @Author  : Codex
# @File    : str_ui_semantic_task.py
# @Description : UI 语义扫描任务表

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import SMALLINT, Index
from sqlalchemy.dialects.mysql import TEXT
from sqlmodel import Field, SQLModel


class StrUiSemanticTask(SQLModel, table=True):
    __tablename__ = "str_ui_semantic_task"
    __table_args__ = (
        Index("idx_ui_semantic_task_space", "funct_project_key", "funct_branch_key", "created_at"),
        Index("idx_ui_semantic_task_status", "status", "is_delete"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    semantic_task_key: str = Field(
        max_length=100,
        index=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="语义扫描任务key",
    )
    funct_project_key: str = Field(max_length=100, index=True, description="功能项目key")
    funct_branch_key: str = Field(max_length=100, index=True, description="功能分支key")
    task_name: str = Field(max_length=200, description="任务名称")

    base_url: str = Field(sa_type=TEXT, description="系统基础地址")
    login_url: str = Field(sa_type=TEXT, description="登录地址")
    page_url_template: str = Field(sa_type=TEXT, description="页面访问模板")
    username: Optional[str] = Field(max_length=200, default="", description="登录账号")
    password: Optional[str] = Field(sa_type=TEXT, default="", description="登录密码")
    headless: int = Field(sa_type=SMALLINT, default=1, description="是否无头模式,1=是 0=否")

    route_source_type: str = Field(max_length=30, default="upload", description="路由来源类型")
    route_catalog_name: Optional[str] = Field(max_length=255, default="", description="路由表文件名")
    route_catalog_raw: Optional[str] = Field(sa_type=TEXT, default="", description="路由表原始文本")
    route_catalog_json: Optional[str] = Field(sa_type=TEXT, default="[]", description="路由表JSON")
    scan_anchor_selector: str = Field(sa_type=TEXT, default="router-outlet", description="业务区域锚点")
    scan_anchor_relation: str = Field(max_length=30, default="sibling", description="业务区域相对关系")

    status: str = Field(max_length=50, default="pending", index=True, description="任务状态")
    current_stage: Optional[str] = Field(max_length=100, default="created", description="当前阶段")
    current_page_route: Optional[str] = Field(sa_type=TEXT, default="", description="当前处理页面")
    total_pages: int = Field(default=0, description="总页面数")
    finished_pages: int = Field(default=0, description="已完成页面数")
    success_pages: int = Field(default=0, description="成功页面数")
    failed_pages: int = Field(default=0, description="失败页面数")
    error_message: Optional[str] = Field(sa_type=TEXT, default="", description="错误信息")

    created_by: str = Field(max_length=100, index=True, description="创建人")
    updated_by: Optional[str] = Field(max_length=100, default=None, description="更新人")
    is_delete: int = Field(sa_type=SMALLINT, default=0, index=True, description="软删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
    started_at: Optional[datetime] = Field(default=None)
    finished_at: Optional[datetime] = Field(default=None)
