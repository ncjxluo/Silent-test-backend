# -*- coding: utf-8 -*-

from typing import List, Optional

from pydantic import BaseModel, Field


class UiEnvRequest(BaseModel):
    env_key: Optional[str] = None
    env_name: str
    base_url: str
    enabled: int = 1


class UiEnvItem(BaseModel):
    env_key: str
    env_name: str
    base_url: str
    enabled: int
    created_at: Optional[int] = None
    updated_at: Optional[int] = None


class UiEnvResponse(BaseModel):
    total_count: int
    envs: List[UiEnvItem]


class UiAccountRequest(BaseModel):
    account_key: Optional[str] = None
    env_key: str
    account_name: str
    account_role: Optional[str] = None
    username_env: str
    password_env: str
    enabled: int = 1


class UiAccountItem(BaseModel):
    account_key: str
    env_key: str
    env_name: Optional[str] = None
    account_name: str
    account_role: Optional[str] = None
    username_env: str
    password_env: str
    enabled: int
    created_at: Optional[int] = None
    updated_at: Optional[int] = None


class UiAccountResponse(BaseModel):
    total_count: int
    accounts: List[UiAccountItem]


class UiCaseManifestItem(BaseModel):
    case_key: str
    case_name: str
    file_path: str
    grep: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    enabled: int = 1


class SyncUiCasesRequest(BaseModel):
    cases: List[UiCaseManifestItem]


class UiCaseItem(UiCaseManifestItem):
    created_at: Optional[int] = None
    updated_at: Optional[int] = None


class UiCaseResponse(BaseModel):
    total_count: int
    cases: List[UiCaseItem]


class UiTaskCase(BaseModel):
    case_key: str
    case_name: str
    file_path: str
    grep: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    account_key: Optional[str] = None


class SendUiTaskRequest(BaseModel):
    task_name: str
    agent_key: str
    env_key: str
    account_key: str
    browser: str = "chromium"
    task_cases: List[UiTaskCase]
