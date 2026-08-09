# -*- coding: utf-8 -*-
# @Time    : 2025/11/3 11:36
# @Author  : lwc
# @File    : str_test_case.py
# @Description : 测试执行过程的表

import uuid
from sqlmodel import Field,SQLModel
from typing import Optional
from sqlalchemy import TEXT, Index
from datetime import datetime


class StrTestCase(SQLModel, table=True):

    __tablename__ = 'str_test_case'
    __table_args__ = (
        Index("idx_str_test_case_suite_status", "suite_key", "case_status"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    suite_key: str = Field(max_length=100, index=True, description="测试任务的key")
    plan_key: str = Field(max_length=100, index=True, description="测试计划的key")
    case_key: str = Field(max_length=100, index=True, description="测试步骤的的key")
    case_status: Optional[int] = Field(default=None, description="这个case成功或失败的标志，0为成功，1为失败")
    remarks: Optional[str] = Field(max_length=100, description="执行的备注")
    sum_zentao_status: Optional[str] = Field(max_length=50, default="未提交", description="提交禅道Bug状态")
    ai_analyse: Optional[str] = Field(sa_type=TEXT, default='', description="ai分析数据")
    created_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000))
    updated_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000))
