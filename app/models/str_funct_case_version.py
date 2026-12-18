# -*- coding: utf-8 -*-
# @File    : str_funct_case_version.py
# @Description : 功能测试用例版本表
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Index, TEXT, UniqueConstraint
from sqlmodel import Field, SQLModel


class StrFunctCaseVersion(SQLModel, table=True):
    """功能用例历史版本。

    本表记录同一分支内一条功能用例的新增、编辑、定稿、废弃、复制基线等版本。
    第一版只支持查看和对比历史，不支持恢复版本。
    """

    __tablename__ = "str_funct_case_version"
    __table_args__ = (
        UniqueConstraint("funct_case_key", "version_no", name="uk_funct_case_version_no"),
        Index("idx_funct_case_version_case", "funct_case_key", "version_no"),
        Index("idx_funct_case_version_set", "case_set_key"),
        Index("idx_funct_case_version_type", "version_type"),
        Index("idx_funct_case_version_source", "source_case_version_key"),
    )

    case_version_key: str = Field(
        max_length=100,
        primary_key=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="功能用例版本uuid",
    )
    funct_case_key: str = Field(max_length=100, index=True, description="功能用例key")
    case_set_key: Optional[str] = Field(max_length=100, index=True, default=None, description="功能用例集key")

    version_no: int = Field(description="版本号,同一funct_case_key下递增")
    version_type: str = Field(
        max_length=50,
        index=True,
        description="版本类型: agent_create|manual_create|manual_edit|agent_edit|finalized|invalidated|reactivated|deprecated|copied_baseline",
    )

    # 版本内容快照。
    funct_case_name: str = Field(max_length=500, description="版本中的用例名称")
    priority: int = Field(default=3, description="版本中的优先级")
    precondition: Optional[str] = Field(default="", sa_type=TEXT, description="版本中的前置条件")
    steps_json: str = Field(sa_type=TEXT, description="版本中的禅道desc/expect步骤JSON")
    status: str = Field(max_length=50, default="draft", index=True, description="版本状态: draft|final|invalid|deprecated")

    # 版本当时的继承与禅道同步状态。
    inherit_status: str = Field(max_length=50, default="own", index=True, description="版本当时继承状态: own|inherited")
    zentao_case_id: Optional[str] = Field(max_length=100, index=True, default=None, description="版本当时关联的禅道case id")
    source_zentao_case_id: Optional[str] = Field(max_length=100, default=None, description="来源禅道case id")
    zentao_sync_status: Optional[str] = Field(max_length=50, default=None, index=True, description="版本当时禅道同步状态")

    # Agent 和来源上下文。
    agent_context_json: Optional[str] = Field(default=None, sa_type=TEXT, description="Agent上下文JSON")
    source_snapshot_json: Optional[str] = Field(default=None, sa_type=TEXT, description="需求/xmind/来源摘要JSON")
    source_case_version_key: Optional[str] = Field(max_length=100, index=True, default=None, description="来源版本key")
    change_reason: Optional[str] = Field(default=None, sa_type=TEXT, description="修改原因")

    created_by: Optional[str] = Field(max_length=100, default=None, description="创建人uuid")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
