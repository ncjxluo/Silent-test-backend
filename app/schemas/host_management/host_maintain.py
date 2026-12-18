from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class TemplateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_name: str = Field(min_length=1, max_length=128)
    is_public: Literal[0, 1] = 0
    description: Optional[str] = Field(default=None, max_length=500)
    script_type: Literal["inline", "remote"] = "inline"
    script_content: str = Field(min_length=1)
    script_path: Optional[str] = Field(default=None, max_length=1024)
    work_dir: Optional[str] = Field(default=None, max_length=1024)
    stop_on_error: Literal[0, 1] = 1


class EditTemplateRequest(TemplateRequest):
    template_key: str = Field(min_length=1, max_length=100)


class TemplateKey(BaseModel):
    model_config = ConfigDict(extra="forbid")
    template_key: str = Field(min_length=1, max_length=100)


class TemplateSummary(BaseModel):
    template_key: str
    template_name: str
    is_public: int
    description: Optional[str]
    creator: Optional[str]
    is_owner: bool
    updated_at: datetime


class TemplateList(BaseModel):
    total_count: int
    templates: List[TemplateSummary]


class TemplateDetail(EditTemplateRequest):
    is_owner: bool


class ExecuteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_name: str = Field(min_length=1, max_length=128)
    template_key: Optional[str] = Field(default=None, min_length=1, max_length=100)
    virtual_keys: List[str] = Field(min_length=1)
    script_type: Literal["inline", "remote"] = "inline"
    script_content: str = Field(min_length=1)
    script_path: Optional[str] = Field(default=None, max_length=1024)
    work_dir: Optional[str] = Field(default=None, max_length=1024)
    stop_on_error: Literal[0, 1] = 1


class TaskKey(BaseModel):
    task_key: str


class TaskSummary(TaskKey):
    task_name: str
    status: str
    total_count: int
    success_count: int
    fail_count: int
    created_at: datetime
    started_at: Optional[datetime]
    finished_at: Optional[datetime]


class TaskList(BaseModel):
    total_count: int
    tasks: List[TaskSummary]


class HostResult(BaseModel):
    detail_key: str
    virtual_name: str
    virtual_ip_address: str
    status: str
    exit_code: Optional[int]
    error_message: Optional[str]
    started_at: Optional[datetime]
    finished_at: Optional[datetime]


class TaskDetail(TaskSummary):
    script_type: str
    script_content: Optional[str] = None
    script_path: Optional[str]
    work_dir: Optional[str]
    stop_on_error: int
    hosts: List[HostResult]
    detail_key: str
    output: Optional[str] = None
