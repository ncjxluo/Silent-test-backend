# -*- coding: utf-8 -*-
# @Description : 操作日志响应模型

from datetime import datetime
from typing import List, Optional

from app.schemas.base_res_model import BaseResponseModel


class OperationLogItemResponse(BaseResponseModel):
    log_key: Optional[int]
    user_key: Optional[str]
    operator: Optional[str]
    oper_type: Optional[str]
    oper_module: Optional[str]
    oper_content: Optional[str]
    oper_ip: Optional[str]
    oper_status: Optional[str]
    created_at: Optional[datetime]


class OperationLogsResponse(BaseResponseModel):
    total_count: int
    logs: List[OperationLogItemResponse]
