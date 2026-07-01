# -*- coding: utf-8 -*-
# @Time    : 2026/6/28 22:10
# @Author  : TRAE
# @File    : str_case_template.py
# @Description : 接口用例模板主表

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import SMALLINT, Index
from sqlmodel import Field, SQLModel


class StrCaseTemplate(SQLModel, table=True):

    __tablename__ = "str_case_template"
    __table_args__ = (
        Index("idx_str_case_template_user_delete", "creator_user_key", "is_delete"),
    )

    template_key: str = Field(
        max_length=100,
        primary_key=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="模板主键",
    )
    template_name: str = Field(max_length=100, description="模板名称")
    scene_type: str = Field(max_length=50, default="ifaceauto", description="模板场景")
    template_desc: Optional[str] = Field(default=None, max_length=500, description="模板说明")
    source_case_key: Optional[str] = Field(default=None, max_length=100, description="最近来源用例key")
    source_case_name: Optional[str] = Field(default=None, max_length=100, description="最近来源用例名称")
    latest_version: int = Field(default=1, description="当前最新版本号")
    latest_version_key: Optional[str] = Field(default=None, max_length=100, description="当前最新版本key")
    latest_slot_count: int = Field(default=0, description="当前最新版本槽位数量")
    creator_user_key: str = Field(max_length=100, index=True, description="创建人用户key")
    is_delete: int = Field(sa_type=SMALLINT, default=0, description="是否删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
