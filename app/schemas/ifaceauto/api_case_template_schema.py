# -*- coding: utf-8 -*-
# @Time    : 2026/6/28 22:10
# @Author  : TRAE
# @File    : api_case_template_schema.py
# @Description : 接口用例模板相关 schema

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.schemas.base_res_model import BaseResponseModel


class CaseTemplateSlotBindingRequest(BaseModel):
    node_id: str
    kind: str
    field: str
    match_field: Optional[str] = None
    match_value: Optional[str] = None
    value_field: Optional[str] = None


class CaseTemplateSlotRequest(BaseModel):
    slot_key: str
    slot_label: str
    field_label: str
    component_category: str
    component_category_label: Optional[str] = None
    component_group_label: Optional[str] = None
    component_name: Optional[str] = None
    thread_group_id: Optional[str] = None
    thread_group_name: Optional[str] = None
    field_type: str
    default_value: Any = None
    current_value_text: Optional[str] = None
    binding: CaseTemplateSlotBindingRequest


class SaveCaseTemplateRequest(BaseModel):
    template_key: Optional[str] = None
    template_name: str
    scene_type: str = "ifaceauto"
    template_desc: Optional[str] = None
    source_case_key: Optional[str] = None
    source_case_name: Optional[str] = None
    template_tree: List[Dict[str, Any]] = Field(default_factory=list)
    slots: List[CaseTemplateSlotRequest] = Field(default_factory=list)
    parent_version_key: Optional[str] = None
    upgrade_summary: Optional[Dict[str, Any]] = None


class SaveCaseTemplateResponse(BaseModel):
    msg: str
    template_key: Optional[str] = None
    version_key: Optional[str] = None
    template_version: Optional[int] = None
    todo_notice_count: Optional[int] = 0


class DeleteCaseTemplateRequest(BaseModel):
    template_key: str


class DeleteCaseTemplateResponse(BaseModel):
    msg: str
    template_key: Optional[str] = None
    case_ref_count: Optional[int] = 0


class CaseTemplateListResponse(BaseResponseModel):
    template_key: Optional[str] = None
    template_name: Optional[str] = None
    scene_type: Optional[str] = None
    template_desc: Optional[str] = None
    source_case_key: Optional[str] = None
    source_case_name: Optional[str] = None
    latest_version: Optional[int] = None
    latest_version_key: Optional[str] = None
    latest_slot_count: Optional[int] = None
    creator_user_key: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class CaseTemplateVersionResponse(BaseResponseModel):
    version_key: Optional[str] = None
    template_key: Optional[str] = None
    template_version: Optional[int] = None
    parent_version_key: Optional[str] = None
    template_desc: Optional[str] = None
    source_case_key: Optional[str] = None
    source_case_name: Optional[str] = None
    slot_count: Optional[int] = None
    creator_user_key: Optional[str] = None
    created_at: Optional[datetime] = None


class CaseTemplateSlotResponse(BaseModel):
    slot_key: str
    slot_label: str
    field_label: str
    component_category: str
    component_category_label: Optional[str] = None
    component_group_label: Optional[str] = None
    component_name: Optional[str] = None
    thread_group_id: Optional[str] = None
    thread_group_name: Optional[str] = None
    field_type: str
    default_value: Any = None
    current_value_text: Optional[str] = None
    binding: Dict[str, Any]


class CaseTemplateDetailResponse(BaseResponseModel):
    template_key: Optional[str] = None
    template_name: Optional[str] = None
    scene_type: Optional[str] = None
    template_desc: Optional[str] = None
    source_case_key: Optional[str] = None
    source_case_name: Optional[str] = None
    template_version: Optional[int] = None
    version_key: Optional[str] = None
    parent_version_key: Optional[str] = None
    latest_version: Optional[int] = None
    latest_version_key: Optional[str] = None
    template_tree: List[Dict[str, Any]] = Field(default_factory=list)
    slots: List[CaseTemplateSlotResponse] = Field(default_factory=list)
    upgrade_summary: Optional[Dict[str, Any]] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    version_created_at: Optional[datetime] = None


class CaseTemplateCaseRefResponse(BaseResponseModel):
    ref_key: Optional[str] = None
    template_key: Optional[str] = None
    version_key: Optional[str] = None
    template_name: Optional[str] = None
    template_version: Optional[int] = None
    case_project_key: Optional[str] = None
    case_branch_key: Optional[str] = None
    case_folder_key: Optional[str] = None
    case_key: Optional[str] = None
    case_name: Optional[str] = None
    owner_user_key: Optional[str] = None
    applied_user_key: Optional[str] = None
    applied_at: Optional[datetime] = None
