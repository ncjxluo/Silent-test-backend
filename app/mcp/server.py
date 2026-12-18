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
from typing import Any, Literal, Optional

from app.dao.ifaceauto.api_reports import ApiReportsDao
from app.services.ifaceauto.api_analysis_service import ApiAnalysisService
from app.services.ifaceauto.api_case_ai_service import ApiCaseAiService
from app.services.ifaceauto.api_reports import ApiReportsService
from app.services.systems.agent_token_service import AgentTokenService
from app.services.test_resource.funct_case_agent_service import FunctCaseAgentService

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
        "case_status": {0: "success", 1: "fail"}.get(case_info.get("raw_case_status")),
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
async def list_funct_case_targets(agent_token: str):
    """列出功能用例项目及其 master 分支下的模块目录。Agent 只能推送至已有 master 分支。"""
    return await FunctCaseAgentService.list_funct_case_targets_by_agent(agent_token)


@mcp.tool()
async def get_requirement_context(agent_token: str, story_id: str):
    """按禅道需求号获取最小需求正文（id/title/spec）、STR 需求锁定快照、历史用例和可匹配的功能项目；读取操作不保存快照。"""
    return await FunctCaseAgentService.get_requirement_context_by_agent(agent_token, story_id)


@mcp.tool()
async def search_functional_case_history(
        agent_token: str,
        story_id: Optional[str] = None,
        keyword: Optional[str] = None,
        funct_project_key: Optional[str] = None,
        include_versions: bool = False,
        limit: int = 20,
):
    """查询 STR 中的历史功能用例。优先按需求号精确查找，也支持按标题/需求号关键词检索。"""
    return await FunctCaseAgentService.search_functional_case_history_by_agent(
        agent_token,
        story_id=story_id,
        keyword=keyword,
        funct_project_key=funct_project_key,
        include_versions=include_versions,
        limit=limit,
    )


@mcp.tool()
async def recommend_funct_modules(
        agent_token: str,
        story_id: str,
        funct_project_key: str,
):
    """基于同需求历史用例推荐 master 分支中的功能模块。只返回候选和依据，不会自动创建模块或保存用例。"""
    return await FunctCaseAgentService.recommend_funct_modules_by_agent(
        agent_token,
        story_id,
        funct_project_key,
    )


@mcp.tool()
async def create_funct_module(
        agent_token: str,
        funct_project_key: str,
        funct_folder_name: str,
        funct_folder_parent_key: str = "0",
):
    """在项目已有 master 分支下创建功能模块。仅在用户明确确认新建模块后调用。"""
    return await FunctCaseAgentService.create_funct_module_by_agent(
        agent_token,
        funct_project_key,
        funct_folder_name,
        funct_folder_parent_key,
    )


@mcp.tool()
async def upload_case_set_attachment(
        agent_token: str,
        file_name: str,
        mime_type: str,
        content_base64: str,
):
    """上传 Agent 生成的 XMind、图片等附件，返回 storage_url；再将该地址放入发布 payload 的 attachments。"""
    return await FunctCaseAgentService.upload_case_set_attachment_by_agent(
        agent_token,
        file_name,
        mime_type,
        content_base64,
    )


@mcp.tool()
async def publish_requirement_case_set(agent_token: str, payload: dict):
    """用户明确确认后发布需求用例集。STR 会按 payload.requirement.source_id 实时读取禅道需求并固化快照；cases[].funct_case_name 仅填写用例主题，STR 自动以禅道正式需求标题生成最终用例标题。payload 不允许指定分支，STR 固定解析项目已有的 master 后逐条保存定稿并同步禅道。"""
    return await FunctCaseAgentService.publish_requirement_case_set_by_agent(agent_token, payload)


@mcp.tool()
async def retry_failed_functional_cases(agent_token: str, failed_cases: list[dict]):
    """仅重试 publish_requirement_case_set 返回的失败项；不会重复发布已经同步成功的用例。"""
    return await FunctCaseAgentService.retry_failed_functional_cases_by_agent(agent_token, failed_cases)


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
    status: Literal["failed", "success", "all"] = "failed",
):
    """分页查询 case 概要；status 可选 failed、success、all，默认 failed。不返回步骤详情。"""
    page = max(1, current_page)
    size = max(1, min(current_count, 100))
    case_keys, total_count = await ApiReportsDao.get_paginated_case_keys(
        suite_key,
        plan_key,
        page,
        size,
        path=path,
        fuzzy_search=fuzzy_search,
        case_status={"failed": "1", "success": "0", "all": None}[status],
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
    """查询单个 case 的执行步骤及 SQL 权限标注，包含请求、响应、断言和变量信息。"""
    steps = await _get_case_steps(suite_key, plan_key, case_key)
    case_map = await ApiReportsDao.get_case_datas(suite_key, plan_key, [case_key])
    case = _case_summary(case_key, case_map)
    for step in steps:
        sql_value, sql_permission = await ApiReportsService.get_step_sql_permission(step)
        if sql_value is not None:
            case["sql"] = sql_value
            case["sql_permission"] = sql_permission
    return {
        "case": case,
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
