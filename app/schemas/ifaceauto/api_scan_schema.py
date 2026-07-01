# -*- coding: utf-8 -*-
# @Time    : 2026/6/24
# @Author  : lwc
# @File    : api_scan_schema.py
# @Description : 接口扫描相关schema

from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
from app.schemas.base_res_model import BaseResponseModel


class StartApiScanTaskRequest(BaseModel):
    task_name: Optional[str] = "接口扫描任务"
    api_project_key: str
    api_branch_key: str
    scan_url: str


class UpdateApiScanChangeStatusRequest(BaseModel):
    change_key: str
    status: str


class ApiScanTaskResponse(BaseResponseModel):
    task_key: str
    task_name: str
    api_project_key: str
    api_branch_key: str
    scan_url: str
    status: str
    progress: int
    creator: str
    total_api_count: int
    matched_api_count: int
    added_count: int
    removed_count: int
    changed_count: int
    affected_case_count: int
    error_message: Optional[str]
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    created_at: datetime


class ApiScanLogResponse(BaseModel):
    time: str
    content: str
    log_level: str


class ApiScanChangeResponse(BaseResponseModel):
    change_key: str
    label: str
    doc_name_old: Optional[str] = None
    doc_name_new: Optional[str] = None
    group_name: Optional[str] = None
    group_key: Optional[str] = None
    change_type: str
    status: str
    risk_level: str
    affected_case_count: int
    match_type: str
    created_at: datetime


class ApiScanChangeDetailItem(BaseModel):
    label: str
    value: str
    risk_level: str
    section: str
    detail_type: str
    field_path: Optional[str] = None


class ApiScanImpactCaseItem(BaseModel):
    case_key: str
    case_name: str
    case_branch_key: str
    node_id: str
    sampler_name: str
    level: str
    reason: str


class ApiScanChangeDetailResponse(BaseModel):
    change_key: str
    label: str
    change_type: str
    status: str
    risk_level: str
    match_type: str
    old_snapshot: str
    new_snapshot: str
    change_details: List[ApiScanChangeDetailItem]
    impact_cases: List[ApiScanImpactCaseItem]
