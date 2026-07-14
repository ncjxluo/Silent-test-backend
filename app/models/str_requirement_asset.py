# -*- coding: utf-8 -*-
# @File    : str_requirement_asset.py
# @Description : 需求快照表
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Index, SMALLINT, TEXT
from sqlmodel import Field, SQLModel


class StrRequirementAsset(SQLModel, table=True):
    """需求快照。

    STR 保存创建/生成用例时看到的需求内容，避免禅道需求后续变更导致历史上下文丢失。
    """

    __tablename__ = "str_requirement_asset"
    __table_args__ = (
        Index("idx_requirement_asset_source", "source_type", "source_id"),
        Index("idx_requirement_asset_snapshot", "source_type", "source_id", "snapshot_version"),
    )

    requirement_asset_key: str = Field(
        max_length=100,
        primary_key=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="需求快照uuid",
    )
    source_type: str = Field(max_length=30, default="zentao", index=True, description="需求来源: zentao|jira|manual")
    source_id: str = Field(max_length=100, index=True, description="来源系统需求号,如禅道story id")
    source_url: Optional[str] = Field(max_length=500, default=None, description="来源系统需求链接")
    product_id: Optional[str] = Field(max_length=100, default=None, description="来源系统产品id")

    title: str = Field(max_length=500, description="需求标题")
    content_html: Optional[str] = Field(default=None, sa_type=TEXT, description="需求HTML内容")
    content_text: Optional[str] = Field(default=None, sa_type=TEXT, description="清洗后的需求文本")
    source_raw_json: Optional[str] = Field(default=None, sa_type=TEXT, description="来源系统原始响应JSON")

    snapshot_hash: Optional[str] = Field(max_length=100, default=None, index=True, description="需求快照hash")
    snapshot_version: int = Field(default=1, description="同一需求的快照版本号")
    snapshot_at: datetime = Field(default_factory=lambda: datetime.now(), description="快照时间")

    created_by: Optional[str] = Field(max_length=100, default=None, description="创建人uuid")
    is_delete: int = Field(sa_type=SMALLINT, default=0, index=True, description="技术软删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
