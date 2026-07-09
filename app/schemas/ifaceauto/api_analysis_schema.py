# -*- coding: utf-8 -*-

from typing import List, Optional

from pydantic import BaseModel


class CreateAnalysisTaskRequest(BaseModel):
    suite_key: str
    plan_key: str
    plan_name: Optional[str] = None
    llm_key: Optional[str] = None


class AnalysisTaskItemResponse(BaseModel):
    id: int
    task_no: Optional[str] = None
    suite_key: str
    plan_key: str
    plan_name: Optional[str] = None
    trigger_user: str
    llm_key: Optional[str] = None
    status: str
    total_cases: int
    processed_cases: int
    success_cases: int
    failed_cases: int
    created_at: int
    updated_at: int
    finished_at: Optional[int] = None


class AnalysisCategoryItemResponse(BaseModel):
    name: str
    count: int


class AnalysisTaskOverviewResponse(BaseModel):
    task: AnalysisTaskItemResponse
    categories: List[AnalysisCategoryItemResponse] = []


class AnalysisTaskLogItemResponse(BaseModel):
    id: int
    task_id: int
    batch_no: int
    stage: str
    status: str
    message: Optional[str] = None
    case_count: int = 0
    success_count: int = 0
    failed_count: int = 0
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    created_at: int


class AnalysisTaskLogsResponse(BaseModel):
    logs: List[AnalysisTaskLogItemResponse] = []


class AnalysisTaskCaseItemResponse(BaseModel):
    id: int
    task_id: int
    suite_key: str
    plan_key: str
    case_key: str
    analysis_status: str
    failure_category: Optional[str] = None
    failure_layer: Optional[str] = None
    summary: Optional[str] = None
    confidence: Optional[float] = None
    has_sql: int = 0
    sql_analysis_status: Optional[str] = None
    sql_problem_summary: Optional[str] = None
    suggested_sql: Optional[str] = None
    error_message: Optional[str] = None
    updated_at: int


class AnalysisTaskCasesResponse(BaseModel):
    total_count: int
    cases: List[AnalysisTaskCaseItemResponse] = []


class AnalysisCaseDetailResponse(BaseModel):
    id: int
    task_id: int
    suite_key: str
    plan_key: str
    case_key: str
    analysis_status: str
    failure_category: Optional[str] = None
    failure_layer: Optional[str] = None
    summary: Optional[str] = None
    confidence: Optional[float] = None
    tags_json: Optional[str] = None
    evidence_json: Optional[str] = None
    repair_suggestions_json: Optional[str] = None
    has_sql: int = 0
    sql_analysis_status: Optional[str] = None
    sql_problem_summary: Optional[str] = None
    suggested_sql: Optional[str] = None
    suggested_sql_reason: Optional[str] = None
    extract_json: Optional[str] = None
    raw_llm_result: Optional[str] = None
    error_message: Optional[str] = None
    updated_at: int
