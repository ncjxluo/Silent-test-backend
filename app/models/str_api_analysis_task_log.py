# -*- coding: utf-8 -*-

from datetime import datetime
from typing import Optional

from sqlalchemy import TEXT, Index
from sqlmodel import Field, SQLModel


class StrApiAnalysisTaskLog(SQLModel, table=True):
    __tablename__ = "str_api_analysis_task_log"
    __table_args__ = (
        Index("idx_analysis_log_task_batch", "task_id", "batch_no"),
    )

    id: Optional[int] = Field(default=None, primary_key=True, description="主键ID")
    task_id: int = Field(index=True, description="所属分析任务ID")
    batch_no: int = Field(default=0, description="批次号")
    stage: str = Field(default="pending", max_length=50, index=True, description="执行阶段")
    status: str = Field(default="success", max_length=50, index=True, description="当前日志状态")
    message: Optional[str] = Field(default=None, sa_type=TEXT, description="日志内容")
    case_count: int = Field(default=0, description="当前批次case数")
    success_count: int = Field(default=0, description="当前批次成功数")
    failed_count: int = Field(default=0, description="当前批次失败数")
    input_tokens: Optional[int] = Field(default=None, description="本批次输入token数")
    output_tokens: Optional[int] = Field(default=None, description="本批次输出token数")
    created_at: int = Field(default_factory=lambda: int(datetime.now().timestamp() * 1000), description="创建时间戳(毫秒)")
