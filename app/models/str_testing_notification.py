"""测试通知待发及投递记录，对应 tools/2026-12-17.sql。"""
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, CHAR, Index, JSON, TEXT, UniqueConstraint
from sqlalchemy.dialects.mysql import INTEGER
from sqlmodel import Field, SQLModel


class StrTestingNotification(SQLModel, table=True):
    __tablename__ = "str_testing_notification"
    __table_args__ = (
        UniqueConstraint("event_key", name="uk_testing_notify_event"),
        Index("idx_testing_notify_queue", "send_status", "next_retry_at", "id"),
        Index("idx_testing_notify_version", "version_key", "event_type", "created_at"),
    )

    id: Optional[int] = Field(default=None, primary_key=True, sa_type=BigInteger)
    event_key: str = Field(sa_type=CHAR(64))
    event_type: str = Field(max_length=20)
    version_key: str = Field(max_length=100)
    task_key: Optional[str] = Field(default=None, max_length=100)
    column_key: Optional[str] = Field(default=None, max_length=100)
    message_key: str = Field(max_length=100)
    operator_key: Optional[str] = Field(default=None, max_length=100)
    receiver_keys: Optional[list[str]] = Field(default=None, sa_type=JSON(none_as_null=True))
    content: str = Field(sa_type=TEXT)
    send_status: str = Field(default="pending", max_length=16)
    retry_count: int = Field(default=0, sa_type=INTEGER(unsigned=True))
    next_retry_at: Optional[datetime] = Field(default=None)
    error_message: Optional[str] = Field(default=None, max_length=500)
    sent_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now, sa_column_kwargs={"onupdate": datetime.now})
