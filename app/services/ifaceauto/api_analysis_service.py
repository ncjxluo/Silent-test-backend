# -*- coding: utf-8 -*-

import ast
import asyncio
import json
import math
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from openai import AsyncOpenAI

from app.dao.ifaceauto.api_analysis_dao import ApiAnalysisDao
from app.dao.ifaceauto.api_reports import ApiReportsDao
from app.services.systems.llms_services import LlmService
from app.utils.myaes import decrypt_with_password


def _now_ms() -> int:
    return int(datetime.now().timestamp() * 1000)


class ApiAnalysisService:
    BATCH_SIZE = 20

    @staticmethod
    async def create_analysis_task(
        suite_key: str,
        plan_key: str,
        plan_name: Optional[str],
        current_user_key: str,
        llm_key: Optional[str] = None,
    ):
        task = await ApiAnalysisDao.create_task(suite_key, plan_key, plan_name, current_user_key, llm_key)
        asyncio.create_task(ApiAnalysisService.run_analysis_task(task.id))
        return task

    @staticmethod
    async def run_analysis_task(task_id: int):
        task = await ApiAnalysisDao.get_task(task_id)
        if task is None:
            return

        await ApiAnalysisDao.update_task(task_id, status="running")
        await ApiAnalysisDao.insert_task_log(task_id, 0, "start", "success", "分析任务已启动")

        failed_cases = await ApiAnalysisDao.get_failed_case_rows(task.suite_key, task.plan_key)
        total_cases = len(failed_cases)
        await ApiAnalysisDao.update_task(task_id, total_cases=total_cases)

        if total_cases == 0:
            await ApiAnalysisDao.insert_task_log(task_id, 0, "completed", "success", "未查询到失败用例")
            await ApiAnalysisDao.update_task(task_id, status="completed", finished_at=_now_ms())
            return

        success_cases = 0
        failed_result_cases = 0
        processed_cases = 0

        for batch_no, start in enumerate(range(0, total_cases, ApiAnalysisService.BATCH_SIZE), start=1):
            batch_rows = failed_cases[start:start + ApiAnalysisService.BATCH_SIZE]
            case_keys = [row.case_key for row in batch_rows]
            await ApiAnalysisDao.insert_task_log(
                task_id, batch_no, "extracting", "success", f"开始提炼第 {batch_no} 批数据", len(batch_rows)
            )
            detail_resp = await ApiReportsDao.get_case_steps(task.suite_key, task.plan_key, case_keys)
            all_steps = [hit["_source"] for hit in detail_resp["hits"]["hits"]]
            grouped_steps: Dict[str, List[dict]] = {}
            for step in all_steps:
                grouped_steps.setdefault(step["case_key"], []).append(step)

            batch_payload = [
                ApiAnalysisService._extract_case_payload(batch_rows[index], grouped_steps.get(batch_rows[index].case_key, []))
                for index in range(len(batch_rows))
            ]

            try:
                llm_results, usage = await ApiAnalysisService._call_llm_batch_analysis(task.llm_key, batch_payload)
                result_map = {item.get("case_key"): item for item in llm_results if item.get("case_key")}
                for item in batch_payload:
                    case_key = item["case_key"]
                    llm_result = result_map.get(case_key)
                    if llm_result is None:
                        failed_result_cases += 1
                        await ApiAnalysisDao.save_case_result(
                            task_id,
                            task.suite_key,
                            task.plan_key,
                            case_key,
                            {
                                "analysis_status": "failed",
                                "summary": "模型未返回该 case 的结构化结果",
                                "extract_json": json.dumps(item, ensure_ascii=False),
                                "error_message": "missing_case_result",
                                "updated_at": _now_ms(),
                            },
                        )
                        continue
                    success_cases += 1
                    await ApiAnalysisDao.save_case_result(
                        task_id,
                        task.suite_key,
                        task.plan_key,
                        case_key,
                        {
                            "analysis_status": "success",
                            "failure_category": llm_result.get("failure_category"),
                            "failure_layer": llm_result.get("failure_layer"),
                            "summary": llm_result.get("summary"),
                            "confidence": llm_result.get("confidence"),
                            "tags_json": json.dumps(llm_result.get("tags", []), ensure_ascii=False),
                            "evidence_json": json.dumps(llm_result.get("evidence", []), ensure_ascii=False),
                            "repair_suggestions_json": json.dumps(llm_result.get("repair_suggestions", []), ensure_ascii=False),
                            "has_sql": 1 if llm_result.get("has_sql") else 0,
                            "sql_analysis_status": llm_result.get("sql_analysis_status"),
                            "sql_problem_summary": llm_result.get("sql_problem_summary"),
                            "suggested_sql": llm_result.get("suggested_sql"),
                            "suggested_sql_reason": llm_result.get("suggested_sql_reason"),
                            "extract_json": json.dumps(item, ensure_ascii=False),
                            "raw_llm_result": json.dumps(llm_result, ensure_ascii=False),
                            "updated_at": _now_ms(),
                        },
                    )
                processed_cases += len(batch_rows)
                await ApiAnalysisDao.insert_task_log(
                    task_id,
                    batch_no,
                    "completed",
                    "success",
                    f"第 {batch_no} 批分析完成",
                    len(batch_rows),
                    success_count=len(result_map),
                    failed_count=max(0, len(batch_rows) - len(result_map)),
                    input_tokens=usage.get("prompt_tokens"),
                    output_tokens=usage.get("completion_tokens"),
                )
            except Exception as exc:
                processed_cases += len(batch_rows)
                failed_result_cases += len(batch_rows)
                for item in batch_payload:
                    await ApiAnalysisDao.save_case_result(
                        task_id,
                        task.suite_key,
                        task.plan_key,
                        item["case_key"],
                        {
                            "analysis_status": "failed",
                            "summary": "批量分析失败",
                            "extract_json": json.dumps(item, ensure_ascii=False),
                            "error_message": str(exc),
                            "updated_at": _now_ms(),
                        },
                    )
                await ApiAnalysisDao.insert_task_log(
                    task_id,
                    batch_no,
                    "calling_llm",
                    "failed",
                    f"第 {batch_no} 批分析失败: {str(exc)}",
                    len(batch_rows),
                    failed_count=len(batch_rows),
                )

            await ApiAnalysisDao.update_task(
                task_id,
                processed_cases=processed_cases,
                success_cases=success_cases,
                failed_cases=failed_result_cases,
            )

        final_status = "completed" if failed_result_cases == 0 else "partial_failed"
        await ApiAnalysisDao.insert_task_log(task_id, 0, "finished", "success", "分析任务执行完成")
        await ApiAnalysisDao.update_task(task_id, status=final_status, finished_at=_now_ms())

    @staticmethod
    def _extract_case_payload(case_row: Any, steps: List[dict]) -> dict:
        ordered_steps = sorted(steps, key=lambda item: float(item.get("step_id", 0)))
        fail_indexes = [
            index for index, step in enumerate(ordered_steps)
            if str(step.get("assert_res_sign", "")).find("失败") >= 0
        ]
        first_fail_index = fail_indexes[0] if fail_indexes else 0
        context_start = max(0, first_fail_index - 2)
        context_end = min(len(ordered_steps), first_fail_index + 2)
        context_steps = ordered_steps[context_start:context_end]
        other_failed_steps = []
        for index in fail_indexes[1:]:
            step = ordered_steps[index]
            other_failed_steps.append(
                {
                    "step_id": str(step.get("step_id", "")),
                    "step_name": step.get("step_name"),
                    "assert_res_details": step.get("assert_res_details"),
                }
            )

        sql_text = None
        for step in ordered_steps:
            request_url = step.get("request_url", "")
            request_param = ApiAnalysisService._safe_json(step.get("request_param"))
            if "precheck" in request_url and isinstance(request_param, dict) and request_param.get("sql"):
                sql_text = request_param.get("sql")
                break

        key_steps = [ApiAnalysisService._normalize_step(step, index == first_fail_index) for index, step in enumerate(ordered_steps) if step in context_steps]
        first_failed_step = key_steps[-1] if key_steps else None
        return {
            "case_key": case_row.case_key,
            "case_status": "fail",
            "remarks": case_row.remarks,
            "sql": sql_text,
            "total_steps": len(ordered_steps),
            "failed_steps_count": len(fail_indexes),
            "first_failed_step_id": first_failed_step.get("step_id") if first_failed_step else None,
            "first_failed_step_name": first_failed_step.get("step_name") if first_failed_step else None,
            "context_steps": key_steps,
            "other_failed_steps": other_failed_steps,
        }

    @staticmethod
    def _normalize_step(step: dict, is_first_failure: bool) -> dict:
        assert_info = ApiAnalysisService._extract_assert_details(step.get("assert_res_details"))
        request_param = ApiAnalysisService._safe_json(step.get("request_param"))
        real_response = ApiAnalysisService._safe_json(step.get("real_response"))
        user_variables = ApiAnalysisService._safe_json(step.get("user_variables"))
        return {
            "step_id": str(step.get("step_id", "")),
            "step_name": step.get("step_name"),
            "request_url": step.get("request_url"),
            "response_time": step.get("response_time"),
            "assert_res_sign": step.get("assert_res_sign"),
            "assert_res_details_raw": step.get("assert_res_details"),
            "assert_info": assert_info,
            "request_param": request_param,
            "real_response": real_response,
            "user_variables": user_variables,
            "is_first_failure": is_first_failure,
        }

    @staticmethod
    def _safe_json(content: Any):
        if content is None:
            return None
        if isinstance(content, (dict, list)):
            return content
        if not isinstance(content, str):
            return content
        text = content.strip()
        if not text:
            return ""
        try:
            return json.loads(text)
        except Exception:
            try:
                return ast.literal_eval(text)
            except Exception:
                return text

    @staticmethod
    def _extract_assert_details(assert_res_details: Any) -> dict:
        if not assert_res_details:
            return {}
        parsed = ApiAnalysisService._safe_json(assert_res_details)
        if not isinstance(parsed, dict):
            return {"raw_text": str(assert_res_details)}

        for assert_path, value in parsed.items():
            if not isinstance(value, dict):
                continue
            details = value.get("details") or {}
            for target_index, target_details in details.items():
                first_detail = target_details[0] if isinstance(target_details, list) and target_details else str(target_details)
                expected = None
                actual = None
                if "期望:" in first_detail and "==>真实返回:" in first_detail:
                    expected_part, actual_part = first_detail.split("==>真实返回:", 1)
                    expected = expected_part.replace("期望:", "").strip()
                    actual = actual_part.split(",匹配结果:", 1)[0].strip()
                return {
                    "assert_path": assert_path,
                    "assert_overall": value.get("overall"),
                    "assert_target_index": target_index,
                    "expected": expected,
                    "actual": actual,
                    "match_result": "匹配失败" if "匹配失败" in first_detail else None,
                    "raw_detail": first_detail,
                }
        return {"raw_text": str(assert_res_details)}

    @staticmethod
    async def _build_llm_client(llm_key: Optional[str]) -> Tuple[AsyncOpenAI, dict]:
        llm_config = None
        if llm_key:
            llm_config = await LlmService.get_llm(llm_key)
        if not llm_config:
            llms = await LlmService.get_all_llm()
            enabled = [item for item in llms.get("llms", []) if item.get("is_enable") == 1]
            if not enabled:
                raise ValueError("未找到可用的启用模型配置")
            llm_key = enabled[0]["llm_key"]
            llm_config = await LlmService.get_llm(llm_key)
        if not llm_config or not llm_config[0].llm_info:
            raise ValueError("模型配置不存在")
        config_dict = json.loads(llm_config[0].llm_info)
        api_key = decrypt_with_password(config_dict.get("api_key"))
        base_url = config_dict.get("base_url")
        if not api_key or not base_url:
            raise ValueError("模型配置缺少 api_key 或 base_url")
        client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=240.0)
        return client, config_dict

    @staticmethod
    async def _call_llm_batch_analysis(llm_key: Optional[str], batch_payload: List[dict]) -> Tuple[List[dict], dict]:
        client, config_dict = await ApiAnalysisService._build_llm_client(llm_key)
        system_prompt = (
            "你是接口自动化失败分析助手。"
            "输入是失败用例数组，每个元素都包含 case_key、SQL、失败步骤上下文和断言提炼信息。"
            "你必须返回 JSON 数组，数组长度应尽量和输入一致。"
            "每个元素必须包含 case_key、failure_category、failure_layer、summary、confidence、tags、"
            "evidence、repair_suggestions、has_sql、sql_analysis_status、sql_problem_summary、suggested_sql、suggested_sql_reason。"
            "不要输出 markdown，不要输出额外说明。"
            "如果信息不足，请给 unknown 分类并说明原因。"
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(batch_payload, ensure_ascii=False)},
        ]
        completion = await client.chat.completions.create(
            model=config_dict.get("model"),
            messages=messages,
            temperature=config_dict.get("temperature", 0.2),
            stream=False,
        )
        content = completion.choices[0].message.content.strip()
        results = ApiAnalysisService._parse_llm_json_result(content)
        usage = {
            "prompt_tokens": getattr(completion.usage, "prompt_tokens", None) if getattr(completion, "usage", None) else None,
            "completion_tokens": getattr(completion.usage, "completion_tokens", None) if getattr(completion, "usage", None) else None,
        }
        return results, usage

    @staticmethod
    def _parse_llm_json_result(result_content: str) -> List[dict]:
        cleaned = result_content.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned.replace("```json", "", 1).strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.replace("```", "", 1).strip()
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3].strip()
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            if isinstance(parsed.get("results"), list):
                return parsed["results"]
            return [parsed]
        if isinstance(parsed, list):
            return parsed
        raise ValueError("模型返回结构不是合法 JSON 数组")

    @staticmethod
    async def get_latest_task(suite_key: str, plan_key: str):
        return await ApiAnalysisDao.get_latest_task(suite_key, plan_key)

    @staticmethod
    async def get_task_overview(task_id: int):
        task = await ApiAnalysisDao.get_task(task_id)
        categories = await ApiAnalysisDao.get_task_category_stats(task_id)
        return {"task": task, "categories": categories}

    @staticmethod
    async def get_task_logs(task_id: int):
        return {"logs": await ApiAnalysisDao.get_task_logs(task_id)}

    @staticmethod
    async def get_task_cases(
        task_id: int,
        current_page: int,
        current_count: int,
        case_key: Optional[str] = None,
        analysis_status: Optional[str] = None,
        failure_category: Optional[str] = None,
    ):
        total_count, cases = await ApiAnalysisDao.get_task_cases(
            task_id, current_page, current_count, case_key, analysis_status, failure_category
        )
        return {"total_count": total_count, "cases": cases}

    @staticmethod
    async def get_case_analysis_detail(case_key: str, suite_key: Optional[str] = None, plan_key: Optional[str] = None):
        return await ApiAnalysisDao.get_case_detail(case_key, suite_key, plan_key)
