"""主机维护脚本模板，对应 tools/2026-12-16.sql。"""
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Index, UniqueConstraint
from sqlalchemy.dialects.mysql import LONGTEXT, TINYINT
from sqlmodel import Field, SQLModel


class StrHostMaintainTemplate(SQLModel, table=True):
    __tablename__ = "str_host_maintain_template"
    __table_args__ = (
        UniqueConstraint("template_key", name="uk_maintain_template_key"),
        Index("idx_maintain_template_personal", "user_key", "is_public", "is_delete", "updated_at"),
        Index("idx_maintain_template_team", "is_public", "is_delete", "updated_at"),
    )

    id: Optional[int] = Field(default=None, primary_key=True, sa_type=BigInteger)
    template_key: str = Field(max_length=100)
    user_key: str = Field(max_length=100)
    is_public: int = Field(default=0, sa_type=TINYINT(unsigned=True))
    template_name: str = Field(max_length=128)
    description: Optional[str] = Field(default=None, max_length=500)
    script_type: str = Field(default="inline", max_length=16)
    script_content: Optional[str] = Field(default=None, sa_type=LONGTEXT)
    script_path: Optional[str] = Field(default=None, max_length=1024)
    work_dir: Optional[str] = Field(default=None, max_length=1024)
    stop_on_error: int = Field(default=1, sa_type=TINYINT(unsigned=True))
    is_delete: int = Field(default=0, sa_type=TINYINT(unsigned=True))
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
