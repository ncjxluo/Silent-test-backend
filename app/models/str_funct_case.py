# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 11:05
# @Author  : lwc
# @File    : str_funct_case.py
# @Description : 功能测试用例当前快照表
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Index, SMALLINT, TEXT
from sqlmodel import Field, SQLModel


class StrFunctCase(SQLModel, table=True):
    """当前分支下当前功能用例的快照表。

    历史版本保存在 str_funct_case_version 中。本表只保存当前可见内容、分支继承关系、
    禅道同步关系和废弃状态，供页面列表与详情快速查询。
    """

    __tablename__ = "str_funct_case"
    __table_args__ = (
        Index("idx_funct_case_space", "funct_project_key", "funct_branch_key", "funct_folder_key"),
        Index("idx_funct_case_set", "case_set_key"),
        Index("idx_funct_case_status", "funct_case_status", "is_delete"),
        Index("idx_funct_case_zentao", "latest_zentao_case_id"),
        Index("idx_funct_case_source", "source_case_key"),
    )

    funct_case_key: str = Field(
        max_length=100,
        primary_key=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="功能用例uuid",
    )

    # 空间归属：项目 / 分支 / 模块。分支用于表达 7.0.1、7.0.2 等产品或测试版本。
    funct_project_key: str = Field(max_length=100, index=True, description="项目uuid")
    funct_branch_key: str = Field(max_length=100, index=True, description="分支uuid")
    funct_folder_key: Optional[str] = Field(max_length=100, index=True, default=None, description="模块/目录uuid")

    # 用例集与当前版本。所有功能用例必须归属到一个 case_set。
    case_set_key: Optional[str] = Field(max_length=100, index=True, default=None, description="所属功能用例集key")
    current_version_key: Optional[str] = Field(max_length=100, index=True, default=None, description="当前版本key")

    # 当前用例快照。步骤保持禅道 desc/expect JSON；UI 自动化字段在派生 ui_case 时再生成。
    funct_case_name: str = Field(max_length=500, description="用例名称/标题")
    funct_case_priority: int = Field(default=3, description="用例优先级")
    funct_case_precondition: Optional[str] = Field(default="", sa_type=TEXT, description="前置条件")
    funct_case_step: str = Field(sa_type=TEXT, description="当前用例步骤,禅道desc/expect JSON")

    # 业务状态。STR 不删除正式用例，只标记废弃；禅道删除由具备权限的管理者处理。
    funct_case_status: str = Field(
        max_length=50,
        default="草稿",
        index=True,
        description="用例状态: 草稿|定稿|失效|废弃",
    )

    # 禅道归属。这里保存当前用例关联的产品和需求号。
    funct_case_belong_to_product: Optional[str] = Field(max_length=100, default="", description="禅道产品id")
    funct_case_belong_to_story: Optional[str] = Field(max_length=100, default="", description="禅道需求id")

    # 继承关系。复制分支后的用例是 inherited，保留来源 case 和来源禅道 case，但不能更新来源禅道 case。
    inherit_status: str = Field(max_length=50, default="own", index=True, description="继承状态: own|inherited")
    source_branch_key: Optional[str] = Field(max_length=100, index=True, default=None, description="来源分支key")
    source_case_key: Optional[str] = Field(max_length=100, index=True, default=None, description="来源功能用例key")
    source_case_version_key: Optional[str] = Field(
        max_length=100,
        index=True,
        default=None,
        description="来源功能用例版本key",
    )
    source_zentao_case_id: Optional[str] = Field(max_length=100, default=None, description="来源禅道case id")

    # 禅道同步状态。inherited 推送禅道时必须新建 case 并切换为 own。
    latest_zentao_case_id: Optional[str] = Field(
        max_length=100,
        index=True,
        default=None,
        description="当前展示/当前分支禅道case id",
    )
    zentao_sync_status: str = Field(
        max_length=50,
        default="未同步",
        index=True,
        description="禅道用例内容同步状态: 继承待同步|未同步|已同步|待更新|同步失败",
    )
    zentao_sync_error: Optional[str] = Field(default=None, sa_type=TEXT, description="最近一次禅道同步错误")
    zentao_synced_at: Optional[datetime] = Field(default=None, description="最近一次成功同步禅道时间")

    # 禅道执行摘要。STR 不维护执行过程，只按需同步禅道结果摘要。
    zentao_execution_status: Optional[str] = Field(
        max_length=50,
        default=None,
        index=True,
        description="禅道执行结果状态: 未同步|未执行|通过|失败|阻塞",
    )
    zentao_execution_synced_at: Optional[datetime] = Field(default=None, description="禅道执行状态同步时间")
    zentao_execution_raw_json: Optional[str] = Field(
        default=None,
        sa_type=TEXT,
        description="禅道执行状态原始响应摘要",
    )

    # 废弃信息。业务上废弃用 funct_case_status=废弃 表达，is_delete 只做技术软删。
    deprecated_reason: Optional[str] = Field(default=None, sa_type=TEXT, description="废弃原因")
    deprecated_at: Optional[datetime] = Field(default=None, description="废弃时间")
    deprecated_by: Optional[str] = Field(max_length=100, default=None, description="废弃人")

    # 用户与审计。
    user_key: str = Field(max_length=100, description="创建人uuid")
    updated_by: Optional[str] = Field(max_length=100, default=None, description="最近更新人uuid")
    is_delete: int = Field(sa_type=SMALLINT, default=0, index=True, description="技术软删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
