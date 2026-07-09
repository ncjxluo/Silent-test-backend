# -*- coding: utf-8 -*-
# @Time    : 2026/7/6
# @Author  : codex
# @File    : api_record_schema.py
# @Description : 接口录制相关请求/响应模型

from pydantic import BaseModel, Field as PydanticField
from typing import Any, List, Optional
from datetime import datetime


class StartRecordSessionRequest(BaseModel):
    case_project_key: str
    case_branch_key: str
    api_project_key: str
    api_branch_key: str
    env_key: Optional[str] = None
    env_url: Optional[str] = None
    whitelist_hosts: List[str] = []


class RecordRequestPayload(BaseModel):
    request_key: Optional[str] = None
    request_order: int
    method: str
    url: str
    path: Optional[str] = None
    query_params_json: Optional[Any] = None
    request_params_json: Optional[Any] = None
    response_body_json: Optional[Any] = None
    response_status: Optional[int] = None
    matched_doc_key: Optional[str] = None
    matched_doc_operationId: Optional[str] = None
    matched_doc_name: Optional[str] = None
    matched_env_key: Optional[str] = None


class SaveRecordRequestsRequest(BaseModel):
    session_key: str
    requests: List[RecordRequestPayload]


class FinishRecordSessionRequest(BaseModel):
    session_key: str


class AgentBindRecordSessionRequest(BaseModel):
    capture_token: str


class AgentUploadRecordItem(BaseModel):
    method: str
    url: str
    path: Optional[str] = None
    query_params_json: Optional[Any] = None
    request_params_json: Optional[Any] = None
    response_body_json: Optional[Any] = None
    response_status: Optional[int] = None


class AgentUploadRecordRequestsRequest(BaseModel):
    capture_token: str
    requests: List[AgentUploadRecordItem]


class RecordParamWriteItem(BaseModel):
    doc_key: str
    param_node_id: str
    param_scope: str = PydanticField(default="req")
    param_name: str
    param_path: Optional[str] = None
    action: str
    recorded_value: Optional[str] = None
    variable_name: Optional[str] = None


class RecordResponseExtractItem(BaseModel):
    path: str
    selected: bool = False
    variable_name: Optional[str] = None


class RecordApplyRequestItem(BaseModel):
    request_key: Optional[str] = None
    request_order: Optional[int] = None
    include_in_steps: bool = True
    matched_doc_key: Optional[str] = None
    matched_doc_name: Optional[str] = None
    method: Optional[str] = None
    url: Optional[str] = None
    param_writes: List[RecordParamWriteItem] = []
    response_extracts: List[RecordResponseExtractItem] = []


class ApplyRecordSessionRequest(BaseModel):
    session_key: str
    requests: List[RecordApplyRequestItem]


class WriteRecordRequestItem(BaseModel):
    request_key: Optional[str] = None
    matched_doc_key: Optional[str] = None
    matched_doc_name: Optional[str] = None
    param_writes: List[RecordParamWriteItem] = []


class WriteRecordRequestApplyRequest(BaseModel):
    session_key: str
    request: WriteRecordRequestItem


class RecordSessionItem(BaseModel):
    session_key: str
    capture_token: str
    case_project_key: str
    case_branch_key: str
    api_project_key: str
    api_branch_key: str
    env_key: Optional[str] = None
    env_url: Optional[str] = None
    whitelist_hosts: List[str] = []
    status: str
    result_json: Optional[str] = None
    error_message: Optional[str] = None
    creator: str
    started_at: datetime
    finished_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class RecordRequestItem(BaseModel):
    request_key: str
    request_order: int
    method: str
    url: str
    path: Optional[str] = None
    query_params_json: Optional[Any] = None
    request_params_json: Optional[Any] = None
    response_body_json: Optional[Any] = None
    response_status: Optional[int] = None
    matched_doc_key: Optional[str] = None
    matched_doc_operationId: Optional[str] = None
    matched_doc_name: Optional[str] = None
    matched_env_key: Optional[str] = None


class RecordSessionDetailResponse(BaseModel):
    session: RecordSessionItem
    requests: List[RecordRequestItem]


class AgentBindRecordSessionResponse(BaseModel):
    session_key: str
    capture_token: str
    env_url: Optional[str] = None
    whitelist_hosts: List[str] = []
    status: str


class AgentUploadRecordRequestsResponse(BaseModel):
    session_key: str
    appended_count: int


class ApplyRecordSessionResponse(BaseModel):
    session_key: str
    updated_doc_count: int
    created_param_record_count: int
    conflict_items: List[str]
    draft_summary: dict


class WriteRecordRequestApplyResponse(BaseModel):
    session_key: str
    request_key: Optional[str] = None
    updated_doc_count: int
    created_param_record_count: int
    conflict_items: List[str]
