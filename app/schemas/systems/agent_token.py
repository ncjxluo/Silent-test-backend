# -*- coding: utf-8 -*-
# @Description : Agent Token schema

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class CreateAgentTokenRequest(BaseModel):
    token_name: Optional[str] = "Codex Agent"
    expires_in: str = "30d"


class RevokeAgentTokenRequest(BaseModel):
    token_key: str


class AgentTokenItemResponse(BaseModel):
    token_key: str
    token_name: str
    token_masked: str
    expires_at: Optional[datetime]
    enabled: int
    last_used_at: Optional[datetime]
    created_at: Optional[datetime]


class AgentTokenListResponse(BaseModel):
    tokens: List[AgentTokenItemResponse]


class CreateAgentTokenResponse(BaseModel):
    token_key: str
    agent_token: str
    token_masked: str
    expires_at: Optional[datetime]
    message: str
