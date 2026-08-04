# -*- coding: utf-8 -*-
# @Time    : 2026/6/5 16:21
# @Author  : lwc
# @File    : server.py
# @Description :

# -*- coding: utf-8 -*-
# app/mcp/server.py
from fastmcp import FastMCP
from fastapi import FastAPI
from datetime import datetime
from collections.abc import Mapping
from typing import Any, Optional

from app.dao.ifaceauto.api_reports import ApiReportsDao
from app.services.ifaceauto.api_analysis_service import ApiAnalysisService
from app.services.ifaceauto.api_case_ai_service import ApiCaseAiService
from app.services.systems.agent_token_service import AgentTokenService

# 全局标记
# _mcp_setup_done = False

# 创建 FastMCP 实例
mcp = FastMCP("str-mcp-server")


def _jsonable(value: Any) -> Any:
    """Convert SQLAlchemy/SQLModel objects and mappings into MCP-friendly data."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, datetime):
        return int(value.timestamp() * 1000)
    if isinstance(value, Mapping):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if hasattr(value, "_mapping"):
        return {str(k): _jsonable(v) for k, v in value._mapping.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(item) for item in value]
    if hasattr(value, "model_dump"):
        return _jsonable(value.model_dump())
    if hasattr(value, "dict"):
        return _jsonable(value.dict())
    return str(value)


def _case_summary(case_key: str, case_map: dict[str, dict]) -> dict:
    case_info = case_map.get(case_key, {})
    return {
        "suite_key": case_info.get("suite_key"),
        "plan_key": case_info.get("plan_key"),
        "case_key": case_key,
        "case_status": "fail",
        "remarks": case_info.get("remarks"),
        "created_at": case_info.get("created_at"),
        "updated_at": case_info.get("updated_at"),
        "ai_analysis_status": case_info.get("ai_analysis_status"),
        "ai_failure_category": case_info.get("ai_failure_category"),
        "ai_summary": case_info.get("ai_summary"),
    }


async def _get_case_steps(suite_key: str, plan_key: str, case_key: str) -> list[dict]:
    detail_resp = await ApiReportsDao.get_case_steps(suite_key, plan_key, [case_key])
    steps = [hit["_source"] for hit in detail_resp.get("hits", {}).get("hits", [])]
    return sorted(steps, key=lambda item: float(item.get("step_id", 0) or 0))


# ================== 定义工具 ==================
@mcp.tool()
async def mcp_whoami(agent_token: str):
    """校验 STR Agent Token，并返回对应用户信息。用于验证 Agent 是否能代表用户访问 STR。"""
    return await AgentTokenService.resolve_token(agent_token)


@mcp.tool()
async def get_ai_case_session(agent_token: str, session_key: str):
    """根据 STR Agent Token 和 AI 写用例 session_key 返回本次生成会话上下文。"""
    return await ApiCaseAiService.get_session_by_agent(agent_token, session_key)


@mcp.tool()
async def search_api_docs(
    agent_token: str,
    session_key: str,
    keyword: str = "",
    method: str = "",
    path: str = "",
    limit: int = 20,
):
    """在 AI 写用例会话绑定的接口中心项目/分支内搜索接口文档，供 Agent 做置信度匹配。"""
    return await ApiCaseAiService.search_api_docs_by_agent(
        agent_token,
        session_key,
        keyword,
        method,
        path,
        limit,
    )


@mcp.tool()
async def get_api_doc_detail(agent_token: str, session_key: str, doc_key: str):
    """根据 doc_key 获取单个接口文档详情，范围限制在 AI 写用例会话绑定的接口中心项目/分支内。"""
    return await ApiCaseAiService.get_api_doc_detail_by_agent(agent_token, session_key, doc_key)


@mcp.tool()
async def submit_ai_case_draft(agent_token: str, session_key: str, draft: dict):
    """提交 Agent 生成的接口自动化用例骨架草稿。平台会校验 doc_key 归属和步骤结构，暂不直接生成最终用例。"""
    return await ApiCaseAiService.submit_ai_case_draft_by_agent(agent_token, session_key, draft)


@mcp.tool()
async def api_report_list_suites(limit: int = 20):
    """列出接口自动化报告任务。返回最近的 suite_key、suite_name、状态和进度，供后续查询计划使用。"""
    suites = await ApiReportsDao.get_all_suites()
    items = []
    for suite in suites[:max(1, min(limit, 100))]:
        item = _jsonable(suite)
        created_at = item.get("created_at")
        item["report_date"] = (
            datetime.fromtimestamp(created_at / 1000).strftime("%Y-%m-%d")
            if isinstance(created_at, (int, float))
            else None
        )
        items.append(item)
    return {"total_count": len(suites), "suites": items}


@mcp.tool()
async def api_report_list_plans(
    suite_key: str,
    current_page: int = 1,
    current_count: int = 20,
    plan_name: Optional[str] = None,
):
    """按 suite_key 分页列出接口自动化测试计划，用于拿到 plan_key。"""
    page = max(1, current_page)
    size = max(1, min(current_count, 100))
    plans = await ApiReportsDao.get_all_plans_new(suite_key, page, size, plan_name)
    total_count = await ApiReportsDao.get_all_plans_counts(suite_key, plan_name)
    return {
        "total_count": total_count[0],
        "current_page": page,
        "current_count": size,
        "plans": _jsonable(plans),
    }


@mcp.tool()
async def api_report_list_failed_cases(
    suite_key: str,
    plan_key: str,
    current_page: int = 1,
    current_count: int = 20,
    path: Optional[str] = None,
    fuzzy_search: Optional[str] = None,
    case_key: Optional[str] = None,
):
    """分页查询失败 case 列表。只返回概要，不返回步骤详情，避免一次性数据过大。"""
    page = max(1, current_page)
    size = max(1, min(current_count, 100))
    case_keys, total_count = await ApiReportsDao.get_paginated_case_keys(
        suite_key,
        plan_key,
        page,
        size,
        path=path,
        fuzzy_search=fuzzy_search,
        case_status="1",
        case_key=case_key,
    )
    case_map = await ApiReportsDao.get_case_datas(suite_key, plan_key, case_keys)
    return {
        "total_count": total_count,
        "current_page": page,
        "current_count": size,
        "cases": [_case_summary(key, case_map) for key in case_keys],
    }


@mcp.tool()
async def api_report_get_case_steps(suite_key: str, plan_key: str, case_key: str):
    """查询单个 case 的完整执行步骤，包含请求、响应、断言和变量信息。"""
    steps = await _get_case_steps(suite_key, plan_key, case_key)
    case_map = await ApiReportsDao.get_case_datas(suite_key, plan_key, [case_key])
    return {
        "case": _case_summary(case_key, case_map),
        "steps": _jsonable(steps),
    }


@mcp.tool()
async def api_report_get_case_context(
    suite_key: str,
    plan_key: str,
    case_key: str,
    context_window: int = 2,
    include_all_steps: bool = False,
):
    """获取面向 Agent 分析的 case 上下文，包含首个失败步骤、前后文、SQL、其他失败步骤和可选全量步骤。"""
    steps = await _get_case_steps(suite_key, plan_key, case_key)
    case_map = await ApiReportsDao.get_case_datas(suite_key, plan_key, [case_key])
    case_info = case_map.get(case_key, {})

    failed_indexes = [
        index
        for index, step in enumerate(steps)
        if "失败" in str(step.get("assert_res_sign", "")) or "失败" in str(step.get("assert_res_details", ""))
    ]
    first_failed_index = failed_indexes[0] if failed_indexes else None
    window = max(0, min(context_window, 10))
    context_steps = []
    if first_failed_index is not None:
        context_start = max(0, first_failed_index - window)
        context_end = min(len(steps), first_failed_index + window + 1)
        context_steps = steps[context_start:context_end]

    sql_text = None
    for step in steps:
        request_url = step.get("request_url", "")
        request_param = ApiAnalysisService._safe_json(step.get("request_param"))
        if "precheck" in str(request_url) and isinstance(request_param, dict) and request_param.get("sql"):
            sql_text = request_param.get("sql")
            break

    normalized_context = [
        ApiAnalysisService._normalize_step(step, index == first_failed_index)
        for index, step in enumerate(steps)
        if step in context_steps
    ]
    failed_steps = [
        ApiAnalysisService._normalize_step(steps[index], index == first_failed_index)
        for index in failed_indexes
    ]

    result = {
        "case": _case_summary(case_key, case_map),
        "sql": sql_text,
        "total_steps": len(steps),
        "failed_steps_count": len(failed_indexes),
        "first_failed_step": (
            ApiAnalysisService._normalize_step(steps[first_failed_index], True)
            if first_failed_index is not None
            else None
        ),
        "context_steps": normalized_context,
        "failed_steps": failed_steps,
        "other_failed_steps": [
            {
                "step_id": str(steps[index].get("step_id", "")),
                "step_name": steps[index].get("step_name"),
                "assert_res_sign": steps[index].get("assert_res_sign"),
                "assert_res_details": steps[index].get("assert_res_details"),
            }
            for index in failed_indexes[1:]
        ],
        "remarks": case_info.get("remarks"),
        "latest_ai_analysis": {
            "status": case_info.get("ai_analysis_status"),
            "category": case_info.get("ai_failure_category"),
            "summary": case_info.get("ai_summary"),
        },
    }
    if include_all_steps:
        result["all_steps"] = [
            ApiAnalysisService._normalize_step(step, index == first_failed_index)
            for index, step in enumerate(steps)
        ]
    return _jsonable(result)


mcp_app = mcp.http_app('/mcp')

if __name__ == "__main__":
    # 使用 Streamable HTTP 传输，独立运行在 8001 端口
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8001)
