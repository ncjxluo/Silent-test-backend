# -*- coding: utf-8 -*-

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class UiSuiteItem(BaseModel):
    suite_key: str
    suite_name: str
    status: Optional[str]
    plan_task_sum: Optional[int] = 0
    created_at: Optional[int]
    updated_at: Optional[int]
    progress: Optional[float] = 0


class UiSuitesResponse(BaseModel):
    suites: List[UiSuiteItem]


class UiPlanItem(BaseModel):
    suite_key: str
    plan_key: str
    plan_name: str
    plan_task_sum: Optional[int] = 0
    executed_case_num: Optional[int] = 0
    failed_case_num: Optional[int] = 0
    env_name: Optional[str] = None
    account_name: Optional[str] = None
    account_role: Optional[str] = None
    browser: Optional[str] = None
    cost_time: Optional[int] = 0
    status: Optional[str]
    created_at: Optional[int]
    updated_at: Optional[int]


class UiPlansResponse(BaseModel):
    total_count: int
    plans: List[UiPlanItem]


class UiStepItem(BaseModel):
    step_id: Optional[str] = None
    step_name: Optional[str] = None
    status: Optional[str] = None
    duration_ms: Optional[int] = None
    duration: Optional[int] = None
    error_message: Optional[str] = None
    screenshot_url: Optional[str] = None
    video_url: Optional[str] = None
    trace_url: Optional[str] = None
    html_report_url: Optional[str] = None
    artifacts: List[Dict] = Field(default_factory=list)


class UiCaseReportItem(BaseModel):
    case_key: str
    case_name: Optional[str] = None
    status: Optional[str] = None
    case_status: Optional[int] = None
    remarks: Optional[str] = None
    error_message: Optional[str] = None
    duration_ms: Optional[int] = None
    duration: Optional[int] = None
    artifacts: List[Dict] = Field(default_factory=list)
    child_item: List[UiStepItem] = Field(default_factory=list)
    steps: List[UiStepItem] = Field(default_factory=list)


class UiCasesResponse(BaseModel):
    total_count: int
    cases: List[UiCaseReportItem]


class UiRunnerStep(BaseModel):
    step_id: Optional[str] = None
    step_name: Optional[str] = None
    status: Optional[str] = None
    duration_ms: Optional[int] = None
    error_message: Optional[str] = None
    artifacts: Dict = Field(default_factory=dict)


class UiRunnerCase(BaseModel):
    case_key: str
    case_name: str
    status: str
    duration_ms: Optional[int] = 0
    error_message: Optional[str] = None
    artifacts: Dict = Field(default_factory=dict)
    steps: List[UiRunnerStep] = Field(default_factory=list)


class UiRunnerResult(BaseModel):
    suite_key: str
    plan_key: str
    plan_name: Optional[str] = None
    status: str
    duration_ms: Optional[int] = 0
    cases: List[UiRunnerCase] = Field(default_factory=list)
