# -*- coding: utf-8 -*-
# @Description : AI 写接口用例 schema

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel


class CreateAiCaseSessionRequest(BaseModel):
    case_project_key: str
    case_branch_key: str
    case_folder_key: Optional[str] = None
    target_name: Optional[str] = ""
    target_description: Optional[str] = ""
    expires_in: str = "24h"


class AiCaseSessionResponse(BaseModel):
    session_key: str
    user_key: str
    case_project_key: str
    case_branch_key: str
    case_folder_key: Optional[str] = None
    api_project_key: str
    api_branch_key: str
    target_name: Optional[str] = ""
    target_description: Optional[str] = ""
    status: str
    expires_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class SubmitAiCaseDraftRequest(BaseModel):
    session_key: str
    draft: dict[str, Any]
