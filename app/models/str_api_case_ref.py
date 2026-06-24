# -*- coding: utf-8 -*-
# @Time    : 2026/6/15 17:29
# @Author  : lwc
# @File    : str_api_case_ref.py
# @Description :

from sqlmodel import SQLModel, Field, Index, UniqueConstraint
from typing import Optional
from datetime import datetime
from sqlalchemy.dialects.mysql import TEXT
import uuid
from sqlalchemy import SMALLINT


class StrApiCaseRef(SQLModel, table=True):

    __tablename__ = 'str_api_case_ref'

    id: Optional[int] = Field(default=None, primary_key=True)
    case_project_key: str = Field(max_length=100, description="用例的项目key")
    case_branch_key: str = Field(max_length=100,  description="用例分支的key")
    case_key: str = Field(max_length=100,  description="用例的key")
    case_name: str = Field(max_length=50,  description="用例的名字")
    api_project_key: str = Field(max_length=100, description="接口的项目key")
    api_branch_key: str = Field(max_length=100, description="接口的分支key")
    operation_id: str = Field(max_length=200,  description="接口的唯一值operation")
    node_id: str = Field(max_length=200, description="节点的id")
    sampler_name: str = Field(max_length=200, description="取样器的名字")
    created_at: datetime = Field(default_factory=lambda: datetime.now())

    __table_args__ = (

        Index(
            "idx_api_change",
            "api_project_key",
            "api_branch_key",
            "operation_id"
        ),

        Index(
            "idx_case_branch",
            "case_project_key",
            "case_branch_key"
        ),

        UniqueConstraint(
            "case_key",
            "operation_id",
            "node_id",
            name="uk_case_operation"
        ),
    )