"""版本测试任务及当前产品验收状态，对应 tools/2026-12-17.sql。"""
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Index, TEXT, UniqueConstraint
from sqlalchemy.dialects.mysql import INTEGER, TINYINT
from sqlmodel import Field, SQLModel


class StrTestingTask(SQLModel, table=True):
    __tablename__ = "str_testing_task"
    __table_args__ = (
        UniqueConstraint("task_key", name="uk_testing_task_key"),
        Index("idx_testing_task_lane", "version_key", "is_delete", "assignee_key", "column_key", "sort_order"),
        Index("idx_testing_task_stage", "version_key", "is_delete", "column_key"),
        Index("idx_testing_task_requirement", "version_key", "correlation_num"),
    )

    id: Optional[int] = Field(default=None, primary_key=True, sa_type=BigInteger)
    task_key: str = Field(max_length=100)
    version_key: str = Field(max_length=100)
    title: str = Field(max_length=200)
    correlation_num: Optional[str] = Field(default=None, max_length=50)
    description: Optional[str] = Field(default=None, sa_type=TEXT)
    priority: Optional[str] = Field(default=None, max_length=20)
    assignee_key: str = Field(max_length=100)
    column_key: Optional[str] = Field(default=None, max_length=100)
    sort_order: int = Field(default=0, sa_type=INTEGER(unsigned=True))
    estimate_minutes: Optional[int] = Field(default=None, sa_type=INTEGER(unsigned=True))
    legacy_expect_day: Optional[str] = Field(default=None, max_length=20)
    estimate_at: Optional[datetime] = Field(default=None)
    started_at: Optional[datetime] = Field(default=None)
    completed_at: Optional[datetime] = Field(default=None)
    acceptance_status: str = Field(default="pending", max_length=16)
    is_delete: int = Field(default=0, sa_type=TINYINT(unsigned=True))
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now, sa_column_kwargs={"onupdate": datetime.now})
