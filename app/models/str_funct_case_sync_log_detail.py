# -*- coding: utf-8 -*-
# @File    : str_funct_case_sync_log_detail.py
# @Description : 功能用例同步任务日志明细
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Index, SMALLINT, TEXT
from sqlmodel import Field, SQLModel


class StrFunctCaseSyncLogDetail(SQLModel, table=True):
    """功能用例同步任务明细。

    一条记录表示某次同步任务中的一条功能用例处理结果。
    """

    __tablename__ = "str_funct_case_sync_log_detail"
    __table_args__ = (
        Index("idx_funct_sync_log_detail_log_key", "sync_log_key"),
        Index("idx_funct_sync_log_detail_case_key", "funct_case_key"),
        Index("idx_funct_sync_log_detail_type_result", "sync_type", "result"),
    )

    sync_log_detail_key: str = Field(
        max_length=100,
        primary_key=True,
        default_factory=lambda: str(uuid.uuid4()),
        description="同步明细key",
    )
    sync_log_key: str = Field(max_length=100, index=True, description="所属同步任务key")

    funct_project_key: str = Field(max_length=100, index=True, description="项目key")
    funct_branch_key: str = Field(max_length=100, index=True, description="分支key")
    funct_folder_key: Optional[str] = Field(max_length=100, default=None, index=True, description="模块key")

    funct_case_key: str = Field(max_length=100, index=True, description="功能用例key")
    current_version_key: Optional[str] = Field(max_length=100, default=None, description="同步时版本key")

    sync_type: str = Field(max_length=50, index=True, description="同步类型: case_content|execution_status")
    latest_zentao_case_id: Optional[str] = Field(max_length=100, default=None, index=True, description="当前禅道case id")

    result: str = Field(max_length=50, index=True, description="结果: success|fail|skip")
    message: Optional[str] = Field(default=None, sa_type=TEXT, description="结果说明")

    request_json: Optional[str] = Field(default=None, sa_type=TEXT, description="请求内容")
    response_json: Optional[str] = Field(default=None, sa_type=TEXT, description="响应内容")
    before_status: Optional[str] = Field(max_length=100, default=None, description="同步前状态")
    after_status: Optional[str] = Field(max_length=100, default=None, description="同步后状态")

    created_by: Optional[str] = Field(max_length=100, default=None, description="触发人")
    is_delete: int = Field(sa_type=SMALLINT, default=0, index=True, description="技术软删除,1=是 0=否")
    created_at: datetime = Field(default_factory=lambda: datetime.now())
