# -*- coding: utf-8 -*-
# @Time    : 2025/11/3 11:35
# @Author  : lwc
# @File    : str_test_suite.py
# @Description : 测试套件，其实应该是测试任务表

import uuid
from typing import Optional
from datetime import datetime

from sqlalchemy import SMALLINT, Index
from sqlmodel import Field, SQLModel


class StrTestSuite(SQLModel, table=True):
    """测试任务表，既承载正式报告任务，也承载临时调试任务。"""

    __tablename__ = 'str_test_suite'
    __table_args__ = (
        Index("idx_str_test_suite_type_created_suite", "type", "created_at", "suite_key"),
    )

    id: Optional[int] = Field(default=None, primary_key=True, description="主键ID")
    user_key: str = Field(max_length=100, description="执行这个任务的用户key")
    suite_key: str = Field(max_length=100, index=True, default_factory=lambda: str(uuid.uuid4()), description="测试任务唯一key")
    suite_name: str = Field(max_length=100, description="测试任务名称")
    suite_agent_key: str = Field(max_length=100, description="执行节点key")
    twins_flame: int = Field(sa_type=SMALLINT, default=0, description="是否开启双生焰监控")
    status: str = Field(max_length=20, description="测试任务状态")
    type: str = Field(max_length=20, description="测试任务类别，例如api或ui")
    suite_type: str = Field(max_length=20, default="report", description="任务域类型：report正式任务，debug调试任务")
    created_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000), description="创建时间戳(毫秒)")
    updated_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000), description="更新时间戳(毫秒)", sa_column_kwargs={
            "onupdate": lambda: int(datetime.now().timestamp() * 1000)
        })
