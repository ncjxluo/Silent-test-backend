# -*- coding: utf-8 -*-

import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class StrApiAnalysisTask(SQLModel, table=True):
    __tablename__ = "str_api_analysis_task"

    id: Optional[int] = Field(default=None, primary_key=True, description="主键ID")
    task_no: str = Field(default_factory=lambda: str(uuid.uuid4()), max_length=100, index=True, description="分析任务编号")
    suite_key: str = Field(max_length=100, index=True, description="测试任务key")
    plan_key: str = Field(max_length=100, index=True, description="测试计划key")
    plan_name: Optional[str] = Field(default=None, max_length=255, description="测试计划名称")
    trigger_user: str = Field(max_length=100, index=True, description="触发任务的用户key")
    llm_key: Optional[str] = Field(default=None, max_length=100, description="使用的大模型配置key")
    status: str = Field(default="pending", max_length=50, index=True, description="任务状态")
    total_cases: int = Field(default=0, description="失败case总数")
    processed_cases: int = Field(default=0, description="已处理case数")
    success_cases: int = Field(default=0, description="分析成功case数")
    failed_cases: int = Field(default=0, description="分析失败case数")
    created_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000), description="创建时间戳(毫秒)")
    updated_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000), description="更新时间戳(毫秒)")
    finished_at: Optional[int] = Field(default=None, description="完成时间戳(毫秒)")
