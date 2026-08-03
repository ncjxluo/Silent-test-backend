# -*- coding: utf-8 -*-

from datetime import datetime
from typing import Optional

from sqlalchemy import TEXT, Index
from sqlmodel import Field, SQLModel


class StrApiAnalysisCaseResult(SQLModel, table=True):
    __tablename__ = "str_api_analysis_case_result"
    __table_args__ = (
        Index("idx_analysis_case_task_case", "task_id", "case_key"),
        Index("idx_analysis_case_suite_plan_case", "suite_key", "plan_key", "case_key"),
    )

    id: Optional[int] = Field(default=None, primary_key=True, description="主键ID")
    task_id: int = Field(index=True, description="所属分析任务ID")
    suite_key: str = Field(max_length=100, index=True, description="测试任务key")
    plan_key: str = Field(max_length=100, index=True, description="测试计划key")
    case_key: str = Field(max_length=100, index=True, description="测试用例key")
    analysis_status: str = Field(default="success", max_length=50, index=True, description="分析状态")
    analysis_source: Optional[str] = Field(default=None, max_length=50, index=True, description="分析来源：rule/llm/skipped")
    failure_category: Optional[str] = Field(default=None, max_length=100, index=True, description="失败分类")
    failure_sub_category: Optional[str] = Field(default=None, max_length=100, index=True, description="失败子分类")
    failure_layer: Optional[str] = Field(default=None, max_length=100, description="失败层级")
    summary: Optional[str] = Field(default=None, sa_type=TEXT, description="分析摘要")
    confidence: Optional[float] = Field(default=None, description="分析置信度")
    is_false_positive: int = Field(default=0, index=True, description="是否疑似误报：0否1是")
    tags_json: Optional[str] = Field(default=None, sa_type=TEXT, description="标签JSON")
    evidence_json: Optional[str] = Field(default=None, sa_type=TEXT, description="证据点JSON")
    repair_suggestions_json: Optional[str] = Field(default=None, sa_type=TEXT, description="修复建议JSON")
    has_sql: int = Field(default=0, description="是否包含SQL：0否1是")
    sql_analysis_status: Optional[str] = Field(default=None, max_length=100, description="SQL专项分析状态")
    sql_problem_summary: Optional[str] = Field(default=None, sa_type=TEXT, description="SQL问题摘要")
    suggested_sql: Optional[str] = Field(default=None, sa_type=TEXT, description="AI建议SQL")
    suggested_sql_reason: Optional[str] = Field(default=None, sa_type=TEXT, description="建议SQL原因说明")
    extract_json: Optional[str] = Field(default=None, sa_type=TEXT, description="规则提炼后的输入JSON")
    raw_assertion_text: Optional[str] = Field(default=None, sa_type=TEXT, description="原始断言文本")
    raw_llm_result: Optional[str] = Field(default=None, sa_type=TEXT, description="LLM原始结构化结果")
    skip_reason: Optional[str] = Field(default=None, max_length=255, description="跳过原因")
    error_message: Optional[str] = Field(default=None, sa_type=TEXT, description="分析失败错误信息")
    created_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000), description="创建时间戳(毫秒)")
    updated_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000), description="更新时间戳(毫秒)")
