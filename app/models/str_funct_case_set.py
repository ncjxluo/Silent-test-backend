# -*- coding: utf-8 -*-
# @File    : str_funct_case_set.py
# @Description : 功能用例集表
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Index, SMALLINT, TEXT
from sqlmodel import Field, SQLModel


class StrFunctCaseSet(SQLModel, table=True):
    """功能用例集。

    case_set 是模块下的一组用例，可以来自需求、手工创建、导入或回归沉淀。
    """

    __tablename__ = "str_funct_case_set"
    __table_args__ = (
        Index("idx_funct_case_set_space", "funct_project_key", "funct_branch_key", "funct_folder_key"),
        Index("idx_funct_case_set_requirement", "requirement_asset_key"),
        Index("idx_funct_case_set_story", "story_id"),
        Index("idx_funct_case_set_agent_run", "agent_run_id"),
        Index("idx_funct_case_set_source", "source_case_set_key"),
    )

    case_set_key: str = Field(
        max_length=100,
        primary_key=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="功能用例集uuid",
    )

    # 空间归属。
    funct_project_key: str = Field(max_length=100, index=True, description="项目uuid")
    funct_branch_key: str = Field(max_length=100, index=True, description="分支uuid")
    funct_folder_key: Optional[str] = Field(max_length=100, index=True, default=None, description="模块/目录uuid")

    # 用例集类型。manual 用于模块下没有明确需求来源的手工用例默认容器。
    case_set_type: str = Field(
        max_length=30,
        default="requirement",
        index=True,
        description="用例集类型: requirement|manual|regression|imported",
    )
    requirement_asset_key: Optional[str] = Field(max_length=100, index=True, default=None, description="需求快照key")
    story_id: Optional[str] = Field(max_length=100, index=True, default=None, description="禅道需求id")
    case_set_title: str = Field(max_length=500, description="用例集标题")
    case_set_status: str = Field(
        max_length=50,
        default="drafting",
        index=True,
        description="用例集状态: drafting|reviewing|finalized|archived",
    )

    # case_set_type 表达业务用途；created_source 表达创建来源。
    created_source: str = Field(
        max_length=30,
        default="str_manual",
        index=True,
        description="创建来源: str_manual|agent|import|branch_copy",
    )
    agent_provider: Optional[str] = Field(
        max_length=30,
        default=None,
        description="Agent提供方: codex|trae，非 Agent 来源为空",
    )

    # Agent 上下文。页面创建的手工用例集可为空。
    agent_run_id: Optional[str] = Field(max_length=100, index=True, default=None, description="Agent一次执行id")
    agent_conversation_id: Optional[str] = Field(max_length=100, default=None, description="Agent会话id")
    generation_mode: Optional[str] = Field(
        max_length=50,
        default=None,
        description="生成模式: single_requirement|related_requirements|manual",
    )
    relation_context_json: Optional[str] = Field(default=None, sa_type=TEXT, description="多需求关系/推荐模块等上下文JSON")
    test_plan_markdown: Optional[str] = Field(default=None, sa_type=TEXT, description="确认后的测试方案Markdown")

    # 分支复制来源。
    source_case_set_key: Optional[str] = Field(max_length=100, index=True, default=None, description="来源用例集key")
    source_branch_key: Optional[str] = Field(max_length=100, index=True, default=None, description="来源分支key")
    source_summary: Optional[str] = Field(default=None, sa_type=TEXT, description="来源摘要")

    created_by: Optional[str] = Field(max_length=100, default=None, description="创建人uuid")
    updated_by: Optional[str] = Field(max_length=100, default=None, description="最近更新人uuid")
    is_delete: int = Field(sa_type=SMALLINT, default=0, index=True, description="技术软删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
