# -*- coding: utf-8 -*-
"""禅道废弃用例清理批次明细。"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Index, SMALLINT, TEXT, UniqueConstraint
from sqlmodel import Field, SQLModel


class StrFunctCaseCleanupItem(SQLModel, table=True):
    __tablename__ = "str_funct_case_cleanup_item"
    __table_args__ = (
        UniqueConstraint("cleanup_batch_key", "funct_case_key", name="uk_funct_cleanup_batch_case"),
        Index("idx_funct_cleanup_item_batch_status", "cleanup_batch_key", "status"),
        Index("idx_funct_cleanup_item_zentao_case", "zentao_case_id"),
    )

    cleanup_item_key: str = Field(max_length=100, primary_key=True, default_factory=lambda: str(uuid.uuid4()))
    cleanup_batch_key: str = Field(max_length=100, index=True)
    funct_case_key: str = Field(max_length=100, index=True)
    funct_folder_key: Optional[str] = Field(max_length=100, default=None)
    funct_folder_name_snapshot: Optional[str] = Field(max_length=255, default=None)
    funct_case_name_snapshot: str = Field(max_length=500)
    case_creator_key: Optional[str] = Field(max_length=100, default=None)
    case_creator_name_snapshot: Optional[str] = Field(max_length=255, default=None)
    zentao_case_id: str = Field(max_length=100, index=True)
    source_sync_status: Optional[str] = Field(max_length=100, default=None)
    status: str = Field(max_length=50, default="pending", index=True)
    message: Optional[str] = Field(default=None, sa_type=TEXT)
    executed_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
