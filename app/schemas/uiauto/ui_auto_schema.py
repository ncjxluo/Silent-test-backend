# -*- coding: utf-8 -*-
# @Time    : 2026/7/14
# @Author  : Codex
# @File    : ui_auto_schema.py
# @Description : UI 语义扫描任务 schema

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class SemanticRouteItem(BaseModel):
    page_name: str
    page_route: str


class CreateSemanticTaskRequest(BaseModel):
    funct_project_key: str
    funct_branch_key: str
    task_name: str
    base_url: str
    login_url: str
    page_url_template: str
    username: Optional[str] = ""
    password: Optional[str] = ""
    route_source_type: Optional[str] = "upload"
    route_catalog_name: Optional[str] = ""
    route_catalog_raw: Optional[str] = ""
    route_catalog_json: list[SemanticRouteItem] = Field(default_factory=list)
    scan_anchor_selector: Optional[str] = "router-outlet"
    scan_anchor_relation: Optional[str] = "sibling"
    headless: bool = True


class DeleteSemanticTaskRequest(BaseModel):
    semantic_task_key: str


class SemanticTaskItem(BaseModel):
    semantic_task_key: str
    funct_project_key: str
    funct_branch_key: str
    task_name: str
    base_url: str
    login_url: str
    page_url_template: str
    scan_anchor_selector: Optional[str] = "router-outlet"
    scan_anchor_relation: Optional[str] = "sibling"
    status: str
    current_stage: Optional[str] = ""
    current_page_route: Optional[str] = ""
    total_pages: int = 0
    finished_pages: int = 0
    success_pages: int = 0
    failed_pages: int = 0
    route_catalog_raw: Optional[str] = ""
    project_name: Optional[str] = ""
    branch_name: Optional[str] = ""
    created_at: Optional[datetime] = None


class SemanticTaskListResponse(BaseModel):
    tasks: list[SemanticTaskItem] = Field(default_factory=list)


class SemanticTaskLogItem(BaseModel):
    task_log_key: str
    stage: Optional[str] = ""
    page_name: Optional[str] = ""
    page_route: Optional[str] = ""
    log_level: str
    message: str
    detail_json: Optional[str] = ""
    created_at: Optional[datetime] = None


class SemanticTaskLogsResponse(BaseModel):
    logs: list[SemanticTaskLogItem] = Field(default_factory=list)


class SemanticSnapshotItem(BaseModel):
    semantic_snapshot_key: str
    semantic_task_key: Optional[str] = ""
    funct_project_key: str
    funct_branch_key: str
    page_name: Optional[str] = ""
    page_route: Optional[str] = ""
    page_url: Optional[str] = ""
    page_title: Optional[str] = ""
    task_name: Optional[str] = ""
    project_name: Optional[str] = ""
    branch_name: Optional[str] = ""
    is_latest: bool = False
    created_at: Optional[datetime] = None
    semantic_tree_json: Optional[dict[str, Any]] = Field(default_factory=dict)
    accessibility_tree_json: Optional[dict[str, Any]] = Field(default_factory=dict)
    raw_snapshot_json: Optional[dict[str, Any]] = Field(default_factory=dict)


class SemanticTaskDetailResponse(BaseModel):
    task: Optional[SemanticTaskItem] = None
    route_catalog_json: list[SemanticRouteItem] = Field(default_factory=list)
    snapshots: list[SemanticSnapshotItem] = Field(default_factory=list)


class SemanticSnapshotListResponse(BaseModel):
    snapshots: list[SemanticSnapshotItem] = Field(default_factory=list)
