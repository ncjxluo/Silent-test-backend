"""测试流转、暂停和产品逐项验收记录，对应 tools/2026-12-17.sql。"""
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Column, Computed, Index, UniqueConstraint
from sqlalchemy.dialects.mysql import DATETIME, INTEGER, TINYINT
from sqlmodel import Field, SQLModel


class StrTestingTaskLog(SQLModel, table=True):
    __tablename__ = "str_testing_task_log"
    __table_args__ = (
        UniqueConstraint("task_key", "open_slot", name="uk_testing_log_active"),
        UniqueConstraint("legacy_log_id", name="uk_testing_log_legacy"),
        Index("idx_testing_log_timeline", "task_key", "entered_at", "id"),
        Index("idx_testing_log_active", "open_slot", "log_type", "column_type", "entered_at"),
    )

    id: Optional[int] = Field(default=None, primary_key=True, sa_type=BigInteger)
    task_key: str = Field(max_length=100)
    column_key: Optional[str] = Field(default=None, max_length=100)
    column_name: Optional[str] = Field(default=None, max_length=60)
    column_type: Optional[str] = Field(default=None, max_length=20)
    log_type: str = Field(max_length=16)
    operator_key: Optional[str] = Field(default=None, max_length=100)
    assignee_key: Optional[str] = Field(default=None, max_length=100)
    remark: Optional[str] = Field(default=None, max_length=500)
    entered_at: datetime = Field(sa_type=DATETIME(fsp=6))
    left_at: Optional[datetime] = Field(default=None, sa_type=DATETIME(fsp=6))
    duration_minutes: Optional[int] = Field(default=None, sa_type=INTEGER(unsigned=True))
    allocated_minutes: Optional[int] = Field(default=None, sa_type=INTEGER(unsigned=True))
    is_cancelled: int = Field(default=0, sa_type=TINYINT(unsigned=True))
    legacy_log_id: Optional[int] = Field(default=None, sa_type=BigInteger)
    open_slot: Optional[int] = Field(default=None, sa_column=Column(TINYINT, Computed(
        "CASE WHEN left_at IS NULL AND log_type IN ('stage', 'pause') THEN 1 ELSE NULL END",
        persisted=True,
    )))
    created_at: datetime = Field(default_factory=datetime.now)
