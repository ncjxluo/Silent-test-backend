# -*- coding: utf-8 -*-
"""功能用例集的方案与附件版本历史。"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Index, TEXT, UniqueConstraint
from sqlmodel import Field, SQLModel


class StrFunctCaseSetVersion(SQLModel, table=True):
    __tablename__ = "str_funct_case_set_version"
    __table_args__ = (
        UniqueConstraint("case_set_key", "version_no", name="uk_funct_case_set_version_no"),
        Index("idx_funct_case_set_version_set", "case_set_key", "version_no"),
    )

    case_set_version_key: str = Field(
        max_length=100,
        primary_key=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="用例集版本uuid",
    )
    case_set_key: str = Field(max_length=100, index=True, description="用例集key")
    version_no: int = Field(description="同一用例集内递增版本号")
    test_plan_markdown: Optional[str] = Field(default=None, sa_type=TEXT, description="该版本测试方案")
    relation_context_json: Optional[str] = Field(default=None, sa_type=TEXT, description="该版本需求关系与模块上下文")
    attachment_snapshot_json: Optional[str] = Field(default=None, sa_type=TEXT, description="该版本关联附件快照")
    change_reason: Optional[str] = Field(default=None, sa_type=TEXT, description="变更说明")
    created_source: Optional[str] = Field(max_length=30, default=None, description="str_manual|agent|import|branch_copy")
    agent_provider: Optional[str] = Field(max_length=30, default=None, description="codex|trae")
    created_by: Optional[str] = Field(max_length=100, default=None, description="创建人uuid")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
