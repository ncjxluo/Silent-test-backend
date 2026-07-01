# -*- coding: utf-8 -*-
# @Time    : 2026/6/28 22:10
# @Author  : TRAE
# @File    : str_case_template_version.py
# @Description : 接口用例模板版本快照表

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import SMALLINT, Index
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlmodel import Field, SQLModel


class StrCaseTemplateVersion(SQLModel, table=True):

    __tablename__ = "str_case_template_version"
    __table_args__ = (
        Index("idx_str_case_template_version_template", "template_key", "template_version"),
        Index("idx_str_case_template_version_delete", "is_delete"),
    )

    version_key: str = Field(
        max_length=100,
        primary_key=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="版本主键",
    )
    template_key: str = Field(max_length=100, index=True, description="模板主键")
    template_version: int = Field(default=1, description="模板版本号")
    parent_version_key: Optional[str] = Field(default=None, max_length=100, description="父版本key")
    template_desc: Optional[str] = Field(default=None, max_length=500, description="版本说明")
    source_case_key: Optional[str] = Field(default=None, max_length=100, description="本版本来源用例key")
    source_case_name: Optional[str] = Field(default=None, max_length=100, description="本版本来源用例名称")
    template_tree: str = Field(sa_type=LONGTEXT, description="模板树快照")
    slot_count: int = Field(default=0, description="版本槽位数量")
    upgrade_summary: Optional[str] = Field(sa_type=LONGTEXT, default=None, description="升级摘要")
    creator_user_key: str = Field(max_length=100, index=True, description="创建人用户key")
    is_delete: int = Field(sa_type=SMALLINT, default=0, description="是否删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
