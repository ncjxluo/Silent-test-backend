# -*- coding: utf-8 -*-
# @File    : str_requirement_attachment.py
# @Description : 需求与用例集附件表
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Index, SMALLINT, TEXT
from sqlmodel import Field, SQLModel


class StrRequirementAttachment(SQLModel, table=True):
    """需求、用例集、版本相关附件。

    禅道需求图片通常挂在 requirement_asset；用户 xmind 通常挂在 case_set。
    """

    __tablename__ = "str_requirement_attachment"
    __table_args__ = (
        Index("idx_requirement_attachment_owner", "owner_type", "owner_key"),
        Index("idx_requirement_attachment_requirement", "requirement_asset_key"),
        Index("idx_requirement_attachment_case_set", "case_set_key"),
        Index("idx_requirement_attachment_hash", "content_hash"),
    )

    attachment_key: str = Field(
        max_length=100,
        primary_key=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="附件uuid",
    )

    owner_type: str = Field(
        max_length=50,
        index=True,
        description="附件所属对象类型: requirement_asset|case_set|case_version",
    )
    owner_key: str = Field(max_length=100, index=True, description="附件所属对象key")
    requirement_asset_key: Optional[str] = Field(max_length=100, index=True, default=None, description="需求快照key")
    case_set_key: Optional[str] = Field(max_length=100, index=True, default=None, description="功能用例集key")

    attachment_type: str = Field(
        max_length=50,
        index=True,
        description="附件类型: zentao_image|user_xmind|user_image|agent_file",
    )
    file_name: Optional[str] = Field(max_length=500, default=None, description="文件名")
    mime_type: Optional[str] = Field(max_length=100, default=None, description="MIME类型")
    storage_url: Optional[str] = Field(max_length=1000, default=None, description="STR内部文件地址")
    original_url: Optional[str] = Field(max_length=1000, default=None, description="来源系统原始地址")
    content_hash: Optional[str] = Field(max_length=100, default=None, index=True, description="附件内容hash")
    parsed_text_json: Optional[str] = Field(default=None, sa_type=TEXT, description="xmind/图片解析结果JSON")

    created_by: Optional[str] = Field(max_length=100, default=None, description="创建人uuid")
    is_delete: int = Field(sa_type=SMALLINT, default=0, index=True, description="技术软删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
