# -*- coding: utf-8 -*-

import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class StrUiAccount(SQLModel, table=True):
    __tablename__ = "str_ui_account"

    id: Optional[int] = Field(default=None, primary_key=True)
    account_key: str = Field(max_length=100, index=True, default_factory=lambda: str(uuid.uuid4()))
    env_key: str = Field(max_length=100, index=True)
    account_name: str = Field(max_length=100)
    account_role: Optional[str] = Field(max_length=100, default=None)
    username_env: str = Field(max_length=100)
    password_env: str = Field(max_length=100)
    enabled: int = Field(default=1)
    created_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000))
    updated_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000), sa_column_kwargs={
        "onupdate": lambda: int(datetime.now().timestamp() * 1000)
    })
