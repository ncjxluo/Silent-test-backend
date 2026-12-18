"""主机维护执行快照和主机明细，对应 tools/2026-12-16.sql。"""
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Index, Text, UniqueConstraint
from sqlalchemy.dialects.mysql import INTEGER, LONGTEXT, TINYINT
from sqlmodel import Field, SQLModel


class StrHostMaintainTask(SQLModel, table=True):
    __tablename__ = "str_host_maintain_task"
    __table_args__ = (
        UniqueConstraint("task_key", name="uk_maintain_task_key"),
        Index("idx_maintain_task_history", "user_key", "created_at", "id"),
        Index("idx_maintain_task_status", "status", "created_at"),
    )

    id: Optional[int] = Field(default=None, primary_key=True, sa_type=BigInteger)
    task_key: str = Field(max_length=100)
    user_key: str = Field(max_length=100)
    task_name: str = Field(max_length=128)
    template_key: Optional[str] = Field(default=None, max_length=100)
    script_type: str = Field(default="inline", max_length=16)
    script_content: Optional[str] = Field(default=None, sa_type=LONGTEXT)
    script_path: Optional[str] = Field(default=None, max_length=1024)
    work_dir: Optional[str] = Field(default=None, max_length=1024)
    stop_on_error: int = Field(default=1, sa_type=TINYINT(unsigned=True))
    status: str = Field(default="pending", max_length=20)
    total_count: int = Field(sa_type=INTEGER(unsigned=True))
    success_count: int = Field(default=0, sa_type=INTEGER(unsigned=True))
    fail_count: int = Field(default=0, sa_type=INTEGER(unsigned=True))
    created_at: datetime = Field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class StrHostMaintainTaskDetail(SQLModel, table=True):
    __tablename__ = "str_host_maintain_task_detail"
    __table_args__ = (
        UniqueConstraint("detail_key", name="uk_maintain_detail_key"),
        UniqueConstraint("task_key", "virtual_key", name="uk_maintain_task_host"),
        Index("idx_maintain_detail_status", "task_key", "status"),
    )

    id: Optional[int] = Field(default=None, primary_key=True, sa_type=BigInteger)
    detail_key: str = Field(max_length=100)
    task_key: str = Field(max_length=100)
    virtual_key: str = Field(max_length=100)
    virtual_name: str = Field(max_length=60)
    virtual_ip_address: str = Field(max_length=60)
    status: str = Field(default="pending", max_length=20)
    output: Optional[str] = Field(default=None, sa_type=LONGTEXT)
    exit_code: Optional[int] = None
    error_message: Optional[str] = Field(default=None, sa_type=Text)
    created_at: datetime = Field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
