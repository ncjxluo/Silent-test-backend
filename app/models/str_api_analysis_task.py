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
    task_type: str = Field(default="manual_plan_analysis", max_length=50, index=True, description="任务类型")
    status: str = Field(default="pending", max_length=50, index=True, description="任务状态")
    total_cases: int = Field(default=0, description="失败case总数")
    processed_cases: int = Field(default=0, description="已处理case数")
    success_cases: int = Field(default=0, description="分析成功case数")
    failed_cases: int = Field(default=0, description="分析失败case数")
    failed_case_count: int = Field(default=0, description="当前plan失败case总数")
    rule_hit_count: int = Field(default=0, description="规则命中case数")
    llm_candidate_count: int = Field(default=0, description="规则未命中且需要LLM兜底的case数")
    llm_analyzed_count: int = Field(default=0, description="LLM实际分析case数")
    llm_skipped_count: int = Field(default=0, description="因限制跳过LLM的case数")
    unknown_count: int = Field(default=0, description="未知问题case数")
    false_positive_count: int = Field(default=0, description="疑似误报case数")
    skip_reason: Optional[str] = Field(default=None, max_length=255, description="跳过原因")
    created_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000), description="创建时间戳(毫秒)")
    updated_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000), description="更新时间戳(毫秒)")
    finished_at: Optional[int] = Field(default=None, description="完成时间戳(毫秒)")
