# -*- coding: utf-8 -*-
# @Time    : 2026/6/30
# @Author  : lwc
# @File    : str_task_column_log.py
# @Description : 任务列流转日志表，记录每次进入/离开列的时间

from sqlmodel import SQLModel, Field
from typing import Optional
from datetime import datetime


class StrTaskColumnLog(SQLModel, table=True):

    __tablename__ = 'str_task_column_log'

    id: Optional[int] = Field(default=None, primary_key=True, description="自增主键")
    task_details_key: str = Field(max_length=100, description="子任务 key")
    column_key: str = Field(max_length=100, description="进入的列 key")
    column_name: str = Field(max_length=60, default=None, description="列名冗余")
    entered_at: datetime = Field(default_factory=lambda: datetime.now(), description="进入该列的时间")
    left_at: Optional[datetime] = Field(default=None, description="离开该列的时间，当前列为 NULL")
