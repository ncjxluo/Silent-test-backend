# -*- coding: utf-8 -*-

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import TEXT
from sqlmodel import Field, SQLModel


class StrUiCase(SQLModel, table=True):
    __tablename__ = "str_ui_case"

    id: Optional[int] = Field(default=None, primary_key=True)
    case_key: str = Field(max_length=100, index=True, default_factory=lambda: str(uuid.uuid4()))
    case_name: str = Field(max_length=200)
    file_path: str = Field(max_length=500)
    grep: Optional[str] = Field(max_length=200, default=None)
    tags_json: Optional[str] = Field(sa_type=TEXT, default="[]")
    enabled: int = Field(default=1)
    created_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000))
    updated_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000), sa_column_kwargs={
        "onupdate": lambda: int(datetime.now().timestamp() * 1000)
    })

