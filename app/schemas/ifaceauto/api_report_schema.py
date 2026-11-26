# -*- coding: utf-8 -*-
# @Time    : 2025/11/11 14:54
# @Author  : lwc
# @File    : api_report_schema.py
# @Description : 定义接口自动化报告树的返回体

from pydantic import BaseModel
from typing import Optional,Dict,List,Union
from pydantic import RootModel
from datetime import datetime
from app.schemas.base_res_model import BaseResponseModel


class ApiSuiteResponse(BaseModel):

    suite_key: Optional[str]
    suite_name: Optional[str]
    status: Optional[str]
    created_at: Optional[int]
    updated_at: Optional[int]
    suite_agent_key: Optional[str] = None
    suite_agent_name: Optional[str] = None
    trigger_user_name: Optional[str] = None
    progress: Optional[str]
    plan_total: Optional[int] = None
    case_total: Optional[int] = None
    case_failed: Optional[int] = None
    pass_rate: Optional[str] = None


class GroupedSuitesResponse(RootModel[Dict[str, List[ApiSuiteResponse]]]):
    pass


class SuiteReportSummaryResponse(BaseModel):
    suite_key: str
    suite_name: Optional[str] = None
    status: Optional[str] = None
    created_at: Optional[int] = None
    updated_at: Optional[int] = None
    start_time: Optional[int] = None
    end_time: Optional[int] = None
    duration_seconds: int = 0
    duration_display: str = "0m"
    suite_agent_key: Optional[str] = None
    suite_agent_name: Optional[str] = None
    trigger_user_name: Optional[str] = None
    plan_total: int = 0
    plan_finished: int = 0
    case_total: int = 0
    case_executed: int = 0
    case_failed: int = 0
    pass_rate: str = "0.00%"
    analysis_status: Optional[str] = None
    analysis_overview_text: Optional[str] = None
    analysis_category_stats: List[dict] = []
    analysis_failed_case_count: int = 0
    analysis_analyzed_case_count: int = 0
    analysis_unknown_count: int = 0
    analysis_false_positive_count: int = 0


class ApiPlansResponse(BaseModel):

    id: Optional[int]
    suite_key: Optional[str]
    plan_key: Optional[str]
    plan_name: Optional[str]
    plan_task_sum: Optional[int]
    executed_case_num: Optional[int]
    failed_case_num: Optional[int]
    status: Optional[str]
    created_at: Optional[int]
    updated_at: Optional[int]
    analysis_status: Optional[str] = None
    failed_case_count: Optional[int] = 0
    rule_hit_count: Optional[int] = 0
    llm_candidate_count: Optional[int] = 0
    llm_analyzed_count: Optional[int] = 0
    llm_skipped_count: Optional[int] = 0
    unknown_count: Optional[int] = 0
    false_positive_count: Optional[int] = 0
    analysis_failed_count: Optional[int] = 0
    analysis_processed_count: Optional[int] = 0
    main_failure_category: Optional[str] = None
    main_failure_count: Optional[int] = 0
    failure_summary: Optional[str] = None
    category_stats: Optional[List[dict]] = []


class PlansResponse(BaseModel):
    total_count: int
    plans: List[ApiPlansResponse]


class CaseStatisticInterFace(BaseModel):
    case_path: Optional[str]
    request_count: Optional[str]
    avg_response_time: Optional[str]
    min_response_time: Optional[str]
    max_response_time: Optional[str]
    median: Optional[str]
    p90_response_time: Optional[str]
    p95_response_time: Optional[str]
    p99_response_time: Optional[str]


class CasesStatisticResponse(BaseModel):
    total_cases: Optional[str] = "暂无数据"
    fail_cases: Optional[str] = "暂无数据"
    success_cases: Optional[str] = "暂无数据"
    pass_rate_percent: Optional[str] = "暂无数据"
    case_statistic: Optional[List[CaseStatisticInterFace]] = []


class CasesItem(BaseModel):
    step_id: Optional[str]
    step_name: Optional[str]
    user_variables: Optional[str]
    request_url: Optional[str]
    request_param: Optional[str]
    real_response: Optional[str]
    response_time: Optional[str]
    assert_res_sign: Optional[str]
    assert_res_details: Optional[str]
    assert_ver_sign: Optional[str]
    assert_time_sign: Optional[str]



class CaseResponse(BaseModel):
    case_key: Optional[str]
    case_status: Optional[str]
    sql: Optional[str] = None
    sql_permission: Optional[str] = None
    remarks: Optional[str]
    sum_zentao_status: Optional[str] = None
    ai_analysis_status: Optional[str] = None
    ai_failure_category: Optional[str] = None
    ai_summary: Optional[str] = None
    child_item: Optional[List[CasesItem]] = []


class CasesResponse(BaseModel):
    total_count: int
    cases: List[CaseResponse]


class PathSelectResponse(BaseModel):
    path: Optional[str]


class EditCaseRequest(BaseModel):
    suite_key: str
    plan_key: str
    case_key: str
    remarks: Optional[str] = None
    ai_analyse: Optional[List] = None


class SubmitZentaoRequest(BaseModel):
    suite_key: str
    plan_key: str
    case_data: dict
    plan_name: str

class MonitorReportRequest(BaseModel):

    start_time: int
    end_time: int


class CasesAiResponse(BaseModel):
    message: str
