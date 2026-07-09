# -*- coding: utf-8 -*-
# @Time    : 2026/7/6
# @Author  : codex
# @File    : str_api_record_request.py
# @Description : 接口录制请求明细表

from sqlmodel import SQLModel, Field, Index
from typing import Optional
from datetime import datetime
from sqlalchemy.dialects.mysql import LONGTEXT, TEXT
import uuid


class StrApiRecordRequest(SQLModel, table=True):

    __tablename__ = 'str_api_record_request'

    id: Optional[int] = Field(default=None, primary_key=True)
    session_key: str = Field(max_length=100, index=True, description="录制会话key")
    request_key: str = Field(max_length=100, index=True, default_factory=lambda: str(uuid.uuid4()))
    request_order: int = Field(default=0, description="请求顺序")
    method: str = Field(max_length=20, description="请求方法")
    url: str = Field(sa_type=TEXT, description="请求完整URL")
    path: Optional[str] = Field(sa_type=TEXT, default=None, description="请求路径")
    query_params_json: Optional[str] = Field(sa_type=LONGTEXT, default=None, description="query参数")
    request_params_json: Optional[str] = Field(sa_type=LONGTEXT, default=None, description="请求参数")
    response_body_json: Optional[str] = Field(sa_type=LONGTEXT, default=None, description="响应体")
    response_status: Optional[int] = Field(default=None, description="响应状态码")
    matched_doc_key: Optional[str] = Field(max_length=100, default=None, index=True, description="匹配接口文档key")
    matched_doc_operationId: Optional[str] = Field(max_length=500, default=None, description="匹配接口operationId")
    matched_doc_name: Optional[str] = Field(max_length=200, default=None, description="匹配接口名称")
    matched_env_key: Optional[str] = Field(max_length=100, default=None, description="匹配环境key")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())

    __table_args__ = (
        Index("idx_api_record_request_session_order", "session_key", "request_order"),
        Index("idx_api_record_request_session_doc", "session_key", "matched_doc_key"),
    )
