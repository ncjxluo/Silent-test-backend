"""测试版本及下发配置，对应 tools/2026-12-17.sql。"""
from datetime import date, datetime
from typing import Optional

from sqlalchemy import BigInteger, Index, TEXT, UniqueConstraint
from sqlalchemy.dialects.mysql import TINYINT
from sqlmodel import Field, SQLModel


class StrTestingVersion(SQLModel, table=True):
    __tablename__ = "str_testing_version"
    __table_args__ = (
        UniqueConstraint("version_key", name="uk_testing_version_key"),
        UniqueConstraint("board_key", name="uk_testing_version_board"),
        Index("idx_testing_version_num", "product_key", "version_num"),
        Index("idx_testing_version_release", "product_key", "is_delete", "is_archived", "release_date"),
    )

    id: Optional[int] = Field(default=None, primary_key=True, sa_type=BigInteger)
    version_key: str = Field(max_length=100)
    product_key: str = Field(max_length=100)
    version_name: Optional[str] = Field(default=None, max_length=200)
    version_num: str = Field(max_length=50)
    release_date: Optional[date] = Field(default=None)
    creator_key: Optional[str] = Field(default=None, max_length=100)
    board_key: Optional[str] = Field(default=None, max_length=100)
    message_key: Optional[str] = Field(default=None, max_length=100)
    dispatch_content: Optional[str] = Field(default=None, sa_type=TEXT)
    is_archived: int = Field(default=0, sa_type=TINYINT(unsigned=True))
    is_delete: int = Field(default=0, sa_type=TINYINT(unsigned=True))
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now, sa_column_kwargs={"onupdate": datetime.now})
