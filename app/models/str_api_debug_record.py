# -*- coding: utf-8 -*-
# @Time    : 2026/7/6 20:30
# @Author  : Codex
# @File    : str_api_debug_record.py
# @Description : 接口自动化调试记录索引表

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Index
from sqlmodel import Field, SQLModel


class StrApiDebugRecord(SQLModel, table=True):
    """记录原始用例与最近一次调试执行链路之间的映射关系。"""

    __tablename__ = 'str_api_debug_record'
    __table_args__ = (
        Index("idx_str_api_debug_record_user_case", "user_key", "case_key"),
        Index("idx_str_api_debug_record_suite_plan", "suite_key", "plan_key"),
        Index("idx_str_api_debug_record_created_at", "created_at"),
        Index("idx_str_api_debug_record_user_case_time", "user_key", "case_key", "created_at"),
    )

    id: Optional[int] = Field(default=None, primary_key=True, description="主键ID")
    debug_key: str = Field(default_factory=lambda: str(uuid.uuid4()), max_length=100, index=True, description="调试记录唯一key")
    user_key: str = Field(max_length=100, description="发起调试的用户key")
    case_key: str = Field(max_length=100, description="原始测试用例key")
    case_name: Optional[str] = Field(default=None, max_length=255, description="原始测试用例名称")
    suite_key: str = Field(max_length=100, description="本次调试生成的suite_key")
    plan_key: str = Field(max_length=100, description="本次调试生成的plan_key")
    created_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000), description="创建时间戳(毫秒)")
    updated_at: int = Field(
        default_factory=lambda: int(datetime.now().timestamp() * 1000),
        description="更新时间戳(毫秒)",
        sa_column_kwargs={"onupdate": lambda: int(datetime.now().timestamp() * 1000)}
    )
