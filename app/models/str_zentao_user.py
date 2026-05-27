# -*- coding: utf-8 -*-
# @Time    : 2026/5/20 11:02
# @Author  : lwc
# @File    : str_zentao_user.py
# @Description : 和禅道对接时候的绑定表

from sqlmodel import Field,SQLModel
from typing import Optional
from datetime import datetime


class StrZentaoUser(SQLModel, table=True):

    __tablename__ = 'str_zentao_user'

    id: Optional[int] = Field(default=None, primary_key=True)
    user_key: str = Field(max_length=100, index=True, description="用户的uuid，作为唯一标识符")
    zentao_username: str = Field(max_length=100, description="禅道的用户")
    zentao_password: str = Field(max_length=100, description="禅道用户的密码")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())