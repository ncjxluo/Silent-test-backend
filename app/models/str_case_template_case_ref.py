# -*- coding: utf-8 -*-
# @Time    : 2026/6/28 22:10
# @Author  : TRAE
# @File    : str_case_template_case_ref.py
# @Description : 模板与用例实例关联表

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import SMALLINT, Index
from sqlmodel import Field, SQLModel


class StrCaseTemplateCaseRef(SQLModel, table=True):

    __tablename__ = "str_case_template_case_ref"
    __table_args__ = (
        Index("idx_str_case_template_case_ref_template", "template_key", "is_delete"),
        Index("idx_str_case_template_case_ref_case", "case_project_key", "case_branch_key", "case_key"),
        Index("idx_str_case_template_case_ref_owner", "owner_user_key", "is_delete"),
    )

    ref_key: str = Field(
        max_length=100,
        primary_key=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="关联记录主键",
    )
    template_key: str = Field(max_length=100, index=True, description="模板主键")
    version_key: str = Field(max_length=100, index=True, description="模板版本key")
    template_name: str = Field(max_length=100, description="模板名称快照")
    template_version: int = Field(default=1, description="模板版本号")
    case_project_key: str = Field(max_length=100, index=True, description="用例项目key")
    case_branch_key: str = Field(max_length=100, index=True, description="用例分支key")
    case_folder_key: Optional[str] = Field(default=None, max_length=100, description="用例目录key")
    case_key: str = Field(max_length=100, index=True, description="用例key")
    case_name: str = Field(max_length=100, description="用例名称")
    owner_user_key: str = Field(max_length=100, index=True, description="当前实例负责人")
    applied_user_key: str = Field(max_length=100, description="最近一次应用或保存人")
    applied_at: datetime = Field(default_factory=lambda: datetime.now(), description="应用时间")
    is_delete: int = Field(sa_type=SMALLINT, default=0, description="是否删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
