# -*- coding: utf-8 -*-
# @Time    : 2026/7/6
# @Author  : codex
# @File    : str_api_doc_param_record.py
# @Description : 接口文档参数录制回写控制表

from sqlmodel import SQLModel, Field, Index
from typing import Optional
from datetime import datetime
from sqlalchemy.dialects.mysql import TEXT
from sqlalchemy import SMALLINT, UniqueConstraint


class StrApiDocParamRecord(SQLModel, table=True):

    __tablename__ = 'str_api_doc_param_record'

    id: Optional[int] = Field(default=None, primary_key=True)
    session_key: str = Field(max_length=100, index=True, description="录制会话key")
    doc_key: str = Field(max_length=100, index=True, description="接口文档key")
    param_node_id: str = Field(max_length=100, index=True, description="参数节点id")
    param_scope: str = Field(max_length=10, description="req/res")
    param_name: str = Field(max_length=200, description="参数名")
    param_path: Optional[str] = Field(sa_type=TEXT, default=None, description="参数路径")
    write_type: str = Field(max_length=30, description="recorded_value/variable_expr")
    record_value: Optional[str] = Field(sa_type=TEXT, default=None, description="录制值")
    variable_name: Optional[str] = Field(max_length=200, default=None, description="变量名")
    status: int = Field(sa_type=SMALLINT, default=1, description="0未生效 1已回写")
    created_by: str = Field(max_length=100, index=True, description="创建人key")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())

    __table_args__ = (
        UniqueConstraint("doc_key", "param_node_id", "param_scope", name="uq_doc_param_record_once"),
        Index("idx_doc_param_record_doc_scope", "doc_key", "param_scope"),
    )
