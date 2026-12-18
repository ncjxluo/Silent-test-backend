"""测试看板阶段及工时分配，对应 tools/2026-12-17.sql。"""
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import BigInteger, Index, Numeric, UniqueConstraint
from sqlalchemy.dialects.mysql import INTEGER
from sqlmodel import Field, SQLModel


class StrTestingColumn(SQLModel, table=True):
    __tablename__ = "str_testing_column"
    __table_args__ = (
        UniqueConstraint("column_key", name="uk_testing_column_key"),
        UniqueConstraint("board_key", "sort_order", name="uk_testing_column_order"),
    )

    id: Optional[int] = Field(default=None, primary_key=True, sa_type=BigInteger)
    column_key: str = Field(max_length=100)
    board_key: str = Field(max_length=100)
    column_name: str = Field(max_length=60)
    column_type: str = Field(max_length=20)
    sort_order: int = Field(sa_type=INTEGER(unsigned=True))
    time_ratio: Decimal = Field(default=Decimal("0.0000"), sa_type=Numeric(5, 4))
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now, sa_column_kwargs={"onupdate": datetime.now})
