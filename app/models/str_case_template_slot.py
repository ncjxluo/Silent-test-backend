# -*- coding: utf-8 -*-
# @Time    : 2026/6/28 22:10
# @Author  : TRAE
# @File    : str_case_template_slot.py
# @Description : 模板槽位定义表

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import SMALLINT, Index
from sqlalchemy.dialects.mysql import LONGTEXT, TEXT
from sqlmodel import Field, SQLModel


class StrCaseTemplateSlot(SQLModel, table=True):

    __tablename__ = "str_case_template_slot"
    __table_args__ = (
        Index("idx_str_case_template_slot_version", "version_key", "slot_order"),
        Index("idx_str_case_template_slot_template", "template_key", "is_delete"),
    )

    template_slot_key: str = Field(
        max_length=100,
        primary_key=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="模板槽位主键",
    )
    template_key: str = Field(max_length=100, index=True, description="模板主键")
    version_key: str = Field(max_length=100, index=True, description="版本主键")
    slot_key: str = Field(max_length=120, description="前端槽位key")
    slot_label: str = Field(max_length=200, description="槽位展示名")
    field_label: str = Field(max_length=200, description="字段展示名")
    component_category: str = Field(max_length=60, description="组件分类")
    component_category_label: Optional[str] = Field(default=None, max_length=120, description="组件分类标签")
    component_group_label: Optional[str] = Field(default=None, max_length=200, description="组件分组标签")
    component_name: Optional[str] = Field(default=None, max_length=120, description="组件名称")
    thread_group_id: Optional[str] = Field(default=None, max_length=100, description="线程组节点id")
    thread_group_name: Optional[str] = Field(default=None, max_length=200, description="线程组名称")
    field_type: str = Field(max_length=50, description="字段类型")
    default_value: Optional[str] = Field(sa_type=LONGTEXT, default=None, description="默认值json")
    current_value_text: Optional[str] = Field(sa_type=TEXT, default=None, description="当前值文本")
    binding: str = Field(sa_type=LONGTEXT, description="槽位绑定信息")
    slot_order: int = Field(default=0, description="槽位顺序")
    is_delete: int = Field(sa_type=SMALLINT, default=0, description="是否删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
