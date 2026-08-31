# -*- coding: utf-8 -*-
"""禅道废弃用例清理批次。"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Index, SMALLINT, TEXT
from sqlmodel import Field, SQLModel


class StrFunctCaseCleanupBatch(SQLModel, table=True):
    __tablename__ = "str_funct_case_cleanup_batch"
    __table_args__ = (
        Index("idx_funct_cleanup_batch_branch_status", "funct_project_key", "funct_branch_key", "status"),
        Index("idx_funct_cleanup_batch_creator_time", "created_by", "created_at"),
    )

    cleanup_batch_key: str = Field(max_length=100, primary_key=True, default_factory=lambda: str(uuid.uuid4()))
    funct_project_key: str = Field(max_length=100, index=True)
    funct_branch_key: str = Field(max_length=100, index=True)
    candidate_count: int = Field(default=0)
    success_count: int = Field(default=0)
    already_absent_count: int = Field(default=0)
    skipped_count: int = Field(default=0)
    fail_count: int = Field(default=0)
    status: str = Field(max_length=50, default="previewed", index=True)
    message: Optional[str] = Field(default=None, sa_type=TEXT)
    created_by: str = Field(max_length=100, index=True)
    confirmed_by: Optional[str] = Field(max_length=100, default=None)
    confirmed_at: Optional[datetime] = Field(default=None)
    started_at: Optional[datetime] = Field(default=None)
    finished_at: Optional[datetime] = Field(default=None)
    is_delete: int = Field(sa_type=SMALLINT, default=0, index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
