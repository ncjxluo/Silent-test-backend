# -*- coding: utf-8 -*-
# @Description : 部署日志响应模型

from datetime import datetime
from typing import List, Optional

from app.schemas.base_res_model import BaseResponseModel


class DeployLogItemResponse(BaseResponseModel):
    deploy_log_key: Optional[int]
    task_id: Optional[str]
    user_key: Optional[str]
    operator: Optional[str]
    app_name: Optional[str]
    app_version: Optional[str]
    vm_name: Optional[str]
    app_line: Optional[str]
    progress: Optional[str]
    content: Optional[str]
    status: Optional[str]
    created_at: Optional[datetime]


class DeployLogsResponse(BaseResponseModel):
    total_count: int
    logs: List[DeployLogItemResponse]
