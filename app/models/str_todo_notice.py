# -*- coding: utf-8 -*-
# @Time    : 2026/6/28 22:10
# @Author  : TRAE
# @File    : str_todo_notice.py
# @Description : 全局待办通知表

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import SMALLINT, Index
from sqlalchemy.dialects.mysql import LONGTEXT, TEXT
from sqlmodel import Field, SQLModel


class StrTodoNotice(SQLModel, table=True):

    __tablename__ = "str_todo_notice"
    __table_args__ = (
        Index("idx_str_todo_notice_receiver", "receiver_user_key", "todo_status", "is_delete"),
        Index("idx_str_todo_notice_biz", "biz_type", "biz_key"),
    )

    notice_key: str = Field(
        max_length=100,
        primary_key=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="待办通知主键",
    )
    todo_type: str = Field(max_length=60, description="待办类型")
    todo_title: str = Field(max_length=200, description="待办标题")
    todo_content: Optional[str] = Field(sa_type=TEXT, default=None, description="待办内容")
    todo_status: str = Field(max_length=30, default="pending", description="待办状态")
    biz_type: str = Field(max_length=60, description="业务类型")
    biz_key: str = Field(max_length=100, description="业务主键")
    project_key: Optional[str] = Field(default=None, max_length=100, description="项目key")
    sender_user_key: Optional[str] = Field(default=None, max_length=100, description="发送人")
    receiver_user_key: str = Field(max_length=100, index=True, description="接收人")
    action_payload: Optional[str] = Field(sa_type=LONGTEXT, default=None, description="前端跳转载荷")
    is_read: int = Field(sa_type=SMALLINT, default=0, description="是否已读,1=是 0=否")
    is_delete: int = Field(sa_type=SMALLINT, default=0, description="是否删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now())
