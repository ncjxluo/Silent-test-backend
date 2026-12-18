"""测试看板模板及版本看板，对应 tools/2026-12-17.sql。"""
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Index, JSON, UniqueConstraint
from sqlalchemy.dialects.mysql import TINYINT
from sqlmodel import Field, SQLModel


class StrTestingBoard(SQLModel, table=True):
    __tablename__ = "str_testing_board"
    __table_args__ = (
        UniqueConstraint("board_key", name="uk_testing_board_key"),
        Index("idx_testing_board_template", "is_template", "is_delete", "updated_at"),
    )

    id: Optional[int] = Field(default=None, primary_key=True, sa_type=BigInteger)
    board_key: str = Field(max_length=100)
    board_name: str = Field(max_length=100)
    board_description: Optional[str] = Field(default=None, max_length=500)
    is_template: int = Field(default=1, sa_type=TINYINT(unsigned=True))
    source_board_key: Optional[str] = Field(default=None, max_length=100)
    work_time_config: dict = Field(sa_type=JSON(none_as_null=True))
    overtime_notify: int = Field(default=0, sa_type=TINYINT(unsigned=True))
    complete_notify_mode: str = Field(default="manual", max_length=16)
    is_delete: int = Field(default=0, sa_type=TINYINT(unsigned=True))
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now, sa_column_kwargs={"onupdate": datetime.now})
