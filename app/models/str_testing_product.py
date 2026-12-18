"""需求任务中心测试产品，对应 tools/2026-12-17.sql。"""
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Index, UniqueConstraint
from sqlalchemy.dialects.mysql import TINYINT
from sqlmodel import Field, SQLModel


class StrTestingProduct(SQLModel, table=True):
    __tablename__ = "str_testing_product"
    __table_args__ = (
        UniqueConstraint("product_key", name="uk_testing_product_key"),
        Index("idx_testing_product_name", "is_delete", "product_name"),
    )

    id: Optional[int] = Field(default=None, primary_key=True, sa_type=BigInteger)
    product_key: str = Field(max_length=100)
    product_name: str = Field(max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)
    is_delete: int = Field(default=0, sa_type=TINYINT(unsigned=True))
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now, sa_column_kwargs={"onupdate": datetime.now})
