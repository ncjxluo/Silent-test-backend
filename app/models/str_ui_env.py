# -*- coding: utf-8 -*-

import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class StrUiEnv(SQLModel, table=True):
    __tablename__ = "str_ui_env"

    id: Optional[int] = Field(default=None, primary_key=True)
    env_key: str = Field(max_length=100, index=True, default_factory=lambda: str(uuid.uuid4()))
    env_name: str = Field(max_length=100)
    base_url: str = Field(max_length=500)
    enabled: int = Field(default=1)
    created_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000))
    updated_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000), sa_column_kwargs={
        "onupdate": lambda: int(datetime.now().timestamp() * 1000)
    })
