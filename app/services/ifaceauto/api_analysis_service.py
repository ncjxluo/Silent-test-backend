# -*- coding: utf-8 -*-

import ast
import asyncio
import json
import math
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

from openai import AsyncOpenAI

from app.dao.ifaceauto.api_analysis_dao import ApiAnalysisDao
from app.dao.ifaceauto.api_reports import ApiReportsDao
from app.services.ifaceauto.api_analysis_rule_engine import ApiAnalysisRuleEngine
from app.services.systems.llms_services import LlmService
from app.utils.myaes import decrypt_with_password


def _now_ms() -> int:
    return int(datetime.now().timestamp() * 1000)


class ApiAnalysisService:
    BATCH_SIZE = 20
    LLM_CANDIDATE_LIMIT = 500
    WORKER_COUNT = 10
    QUEUE_MAXSIZE = 5000
    SCAN_PLAN_LIMIT = 50
    ENQUEUE_CASE_LIMIT_PER_TICK = 1000
    ENQUEUE_CASE_LIMIT_PER_PLAN = 200

    _analysis_case_queue: Optional[asyncio.Queue] = None
    _queued_case_keys: Set[str] = set()
    _queued_case_lock: Optional[asyncio.Lock] = None

    @classmethod
    def _get_case_queue(cls) -> asyncio.Queue:
        if cls._analysis_case_queue is None:
            cls._analysis_case_queue = asyncio.Queue(maxsize=cls.QUEUE_MAXSIZE)
        return cls._analysis_case_queue

    @classmethod
    def _get_case_lock(cls) -> asyncio.Lock:
        if cls._queued_case_lock is None:
            cls._queued_case_lock = asyncio.Lock()
        return cls._queued_case_lock

    @staticmethod
    def _case_job_key(job: dict) -> str:
        return f"{job['suite_key']}:{job['plan_key']}:{job['case_key']}"

    @staticmethod
    async def create_analysis_task(
        suite_key: str,
        plan_key: str,
        plan_name: Optional[str],
        current_user_key: str,
        llm_key: Optional[str] = None,
    ):
        task, created = await ApiAnalysisDao.get_or_create_plan_analysis_task(
            suite_key,
            plan_key,
            plan_name,
            current_user_key,
        )
        if llm_key and task.llm_key != llm_key:
            await ApiAnalysisDao.update_task(task.id, llm_key=llm_key)
            task.llm_key = llm_key
        await ApiAnalysisService.enqueue_plan_unanalyzed_cases(task)
        return task

    @staticmethod
    async def dispatch_finished_plan_analysis_tasks(limit: int = SCAN_PLAN_LIMIT) -> int:
        plans = await ApiAnalysisDao.list_finished_plans_with_failed_cases(limit)
        enqueued_count = 0
        for plan in plans:
            task, _ = await ApiAnalysisDao.get_or_create_plan_analysis_task(
                plan["suite_key"],
                plan["plan_key"],
                plan.get("plan_name"),
                plan.get("trigger_user") or "",
            )
            enqueued_count += await ApiAnalysisService.enqueue_plan_unanalyzed_cases(
                task,
                remaining_tick_limit=ApiAnalysisService.ENQUEUE_CASE_LIMIT_PER_TICK - enqueued_count,
            )
            if enqueued_count >= ApiAnalysisService.ENQUEUE_CASE_LIMIT_PER_TICK:
                break
        return enqueued_count

    @staticmethod
    async def enqueue_plan_unanalyzed_cases(task, remaining_tick_limit: int = ENQUEUE_CASE_LIMIT_PER_TICK) -> int:
        if remaining_tick_limit <= 0:
            return 0
        progress = await ApiAnalysisService.refresh_plan_task_progress(task.id, task.suite_key, task.plan_key)
        failed_case_count = progress.get("failed_case_count", 0)
        processed_cases = progress.get("processed_cases", 0)
        if failed_case_count == 0:
            await ApiAnalysisDao.update_task(task.id, status="success", finished_at=_now_ms())
            return 0
        if processed_cases >= failed_case_count:
            final_status = "partial_failed" if progress.get("failed_cases", 0) else "success"
            await ApiAnalysisDao.update_task(task.id, status=final_status, finished_at=_now_ms())
            return 0

        limit = min(ApiAnalysisService.ENQUEUE_CASE_LIMIT_PER_PLAN, remaining_tick_limit)
        case_rows = await ApiAnalysisDao.get_unanalyzed_failed_case_rows(task.suite_key, task.plan_key, limit)
        enqueued_count = 0
        for case_row in case_rows:
            job = {
                "task_id": task.id,
                "suite_key": task.suite_key,
                "plan_key": task.plan_key,
                "case_key": case_row.case_key,
                "trigger_user": task.trigger_user,
                "llm_key": task.llm_key,
            }
            enqueue_result = await ApiAnalysisService.enqueue_case_job(job)
            if enqueue_result is False:
                break
            if enqueue_result is True:
                enqueued_count += 1

        if enqueued_count > 0 and task.status not in ["rule_running", "llm_running"]:
            await ApiAnalysisDao.update_task(task.id, status="pending")
            await ApiAnalysisDao.insert_task_log(
                task.id,
                0,
                "enqueue",
                "success",
                f"已加入 {enqueued_count} 个失败 case 到分析队列",
                enqueued_count,
            )
        return enqueued_count

    @staticmethod
    async def enqueue_case_job(job: dict) -> Optional[bool]:
        queue = ApiAnalysisService._get_case_queue()
        lock = ApiAnalysisService._get_case_lock()
        key = ApiAnalysisService._case_job_key(job)
        async with lock:
            if key in ApiAnalysisService._queued_case_keys:
                return None
            if queue.full():
                return False
            queue.put_nowait(job)
            ApiAnalysisService._queued_case_keys.add(key)
            return True

    @staticmethod
    async def api_case_analysis_worker_manager(worker_count: int = WORKER_COUNT):
        workers = [
            asyncio.create_task(ApiAnalysisService.api_case_analysis_worker(worker_id))
            for worker_id in range(worker_count)
        ]
        await asyncio.gather(*workers)

    @staticmethod
    async def api_case_analysis_worker(worker_id: int):
        queue = ApiAnalysisService._get_case_queue()
        while True:
            job = await queue.get()
            key = ApiAnalysisService._case_job_key(job)
            try:
                await ApiAnalysisService.analyze_one_case_job(job, worker_id)
            except Exception as exc:
                await ApiAnalysisService.save_case_analysis_failed_result(job, "worker", exc)
            finally:
                await ApiAnalysisService.refresh_plan_task_progress(
                    job["task_id"], job["suite_key"], job["plan_key"]
                )
                lock = ApiAnalysisService._get_case_lock()
                async with lock:
                    ApiAnalysisService._queued_case_keys.discard(key)
                queue.task_done()

    @staticmethod
    async def analyze_one_case_job(job: dict, worker_id: int):
        await ApiAnalysisDao.update_task(job["task_id"], status="rule_running")
        case_row = await ApiAnalysisDao.get_case_row(job["suite_key"], job["plan_key"], job["case_key"])
        if case_row is None:
            raise ValueError("未找到失败 case 记录")

        detail_resp = await ApiReportsDao.get_case_steps(job["suite_key"], job["plan_key"], [job["case_key"]])
        steps = [hit["_source"] for hit in detail_resp["hits"]["hits"]]
        payload = ApiAnalysisService._extract_case_payload(case_row, steps)
        rule_result = ApiAnalysisRuleEngine.analyze(payload)
        if rule_result.matched:
            await ApiAnalysisDao.save_case_result(
                job["task_id"],
                job["suite_key"],
                job["plan_key"],
                job["case_key"],
                ApiAnalysisService._build_rule_case_result(payload, rule_result),
            )
            return

        await ApiAnalysisDao.update_task(job["task_id"], status="llm_running")
        try:
            llm_result, _ = await ApiAnalysisService._call_llm_case_analysis(
                job.get("llm_key"),
                payload,
                job.get("trigger_user"),
            )
            await ApiAnalysisDao.save_case_result(
                job["task_id"],
                job["suite_key"],
                job["plan_key"],
                job["case_key"],
                ApiAnalysisService._build_llm_case_result(payload, llm_result),
            )
        except Exception as exc:
            await ApiAnalysisService.save_case_analysis_failed_result(job, "llm", exc, payload)

    @staticmethod
    async def save_case_analysis_failed_result(job: dict, stage: str, exc: Exception, payload: Optional[dict] = None):
        payload = payload or {
            "case_key": job.get("case_key"),
            "case_status": "fail",
            "raw_assertion_text": "",
        }
        await ApiAnalysisDao.save_case_result(
            job["task_id"],
            job["suite_key"],
            job["plan_key"],
            job["case_key"],
            ApiAnalysisService._build_failed_case_result(payload, stage, exc),
        )

    @staticmethod
    async def refresh_plan_task_progress(task_id: int, suite_key: str, plan_key: str) -> dict:
        progress = await ApiAnalysisDao.get_plan_analysis_progress(suite_key, plan_key)
        failed_case_count = int(progress.get("failed_case_count") or 0)
        processed_cases = int(progress.get("processed_cases") or 0)
        failed_cases = int(progress.get("failed_cases") or 0)
        status = "rule_running" if processed_cases > 0 else "pending"
        finished_at = None
        if failed_case_count == 0:
            status = "success"
            finished_at = _now_ms()
        elif processed_cases >= failed_case_count:
            status = "partial_failed" if failed_cases else "success"
            finished_at = _now_ms()

        await ApiAnalysisDao.update_task(
            task_id,
            status=status,
            total_cases=failed_case_count,
            failed_case_count=failed_case_count,
            processed_cases=processed_cases,
            success_cases=int(progress.get("success_cases") or 0),
            failed_cases=failed_cases,
            rule_hit_count=int(progress.get("rule_hit_count") or 0),
            llm_analyzed_count=int(progress.get("llm_analyzed_count") or 0),
            llm_skipped_count=int(progress.get("llm_skipped_count") or 0),
            unknown_count=int(progress.get("unknown_count") or 0),
            false_positive_count=int(progress.get("false_positive_count") or 0),
            finished_at=finished_at,
        )
        return progress

    @staticmethod
    async def run_next_pending_plan_analysis_task() -> bool:
        task = await ApiAnalysisDao.get_pending_plan_analysis_task()
        if not task:
            return False
        await ApiAnalysisService.run_plan_analysis_task(task.id)
        return True

    @staticmethod
    async def run_plan_analysis_task(task_id: int):
        task = await ApiAnalysisDao.get_task(task_id)
        if task is None:
            return

        try:
            await ApiAnalysisService._run_plan_analysis_task(task)
        except Exception as exc:
            await ApiAnalysisDao.insert_task_log(
                task_id,
                0,
                "failed",
                "failed",
                f"plan 失败 case 分析任务异常: {str(exc)}",
            )
            await ApiAnalysisDao.update_task(task_id, status="failed", failed_cases=task.failed_case_count or task.total_cases)
            raise

    @staticmethod
    async def _run_plan_analysis_task(task):
        task_id = task.id
        await ApiAnalysisDao.update_task(
            task_id,
            status="rule_running",
            processed_cases=0,
            success_cases=0,
            failed_cases=0,
            rule_hit_count=0,
            llm_candidate_count=0,
            llm_analyzed_count=0,
            llm_skipped_count=0,
            unknown_count=0,
            false_positive_count=0,
            skip_reason=None,
            finished_at=None,
        )
        await ApiAnalysisDao.insert_task_log(task_id, 0, "start", "success", "plan 失败 case 分析任务已启动")

        failed_cases = await ApiAnalysisDao.get_failed_case_rows(task.suite_key, task.plan_key)
        failed_case_count = len(failed_cases)
        await ApiAnalysisDao.update_task(task_id, total_cases=failed_case_count, failed_case_count=failed_case_count)

        if failed_case_count == 0:
            await ApiAnalysisDao.insert_task_log(task_id, 0, "completed", "success", "当前 plan 无失败 case")
            await ApiAnalysisDao.update_task(
                task_id,
                status="success",
                processed_cases=0,
                success_cases=0,
                failed_cases=0,
                finished_at=_now_ms(),
            )
            return

        rule_engine = ApiAnalysisRuleEngine()
        llm_candidates: List[dict] = []
        rule_hit_count = 0
        false_positive_count = 0
        processed_cases = 0

        for batch_no, start in enumerate(range(0, failed_case_count, ApiAnalysisService.BATCH_SIZE), start=1):
            batch_rows = failed_cases[start:start + ApiAnalysisService.BATCH_SIZE]
            case_keys = [row.case_key for row in batch_rows]
            await ApiAnalysisDao.insert_task_log(
                task_id, batch_no, "rule_extracting", "success", f"开始提炼第 {batch_no} 批失败 case", len(batch_rows)
            )
            detail_resp = await ApiReportsDao.get_case_steps(task.suite_key, task.plan_key, case_keys)
            all_steps = [hit["_source"] for hit in detail_resp["hits"]["hits"]]
            grouped_steps: Dict[str, List[dict]] = {}
            for step in all_steps:
                grouped_steps.setdefault(step["case_key"], []).append(step)

            for case_row in batch_rows:
                payload = ApiAnalysisService._extract_case_payload(case_row, grouped_steps.get(case_row.case_key, []))
                rule_result = rule_engine.analyze(payload)
                if rule_result.matched:
                    rule_hit_count += 1
                    if rule_result.is_false_positive:
                        false_positive_count += 1
                    await ApiAnalysisDao.save_case_result(
                        task_id,
                        task.suite_key,
                        task.plan_key,
                        case_row.case_key,
                        ApiAnalysisService._build_rule_case_result(payload, rule_result),
                    )
                else:
                    llm_candidates.append(payload)
                processed_cases += 1

            await ApiAnalysisDao.update_task(
                task_id,
                processed_cases=processed_cases,
                success_cases=rule_hit_count,
                rule_hit_count=rule_hit_count,
                false_positive_count=false_positive_count,
                llm_candidate_count=len(llm_candidates),
            )

        await ApiAnalysisDao.update_task(task_id, status="rule_completed", llm_candidate_count=len(llm_candidates))
        await ApiAnalysisDao.insert_task_log(
            task_id,
            0,
            "rule_completed",
            "success",
            f"规则分析完成，命中 {rule_hit_count} 个，LLM 候选 {len(llm_candidates)} 个",
            failed_case_count,
            success_count=rule_hit_count,
        )

        if len(llm_candidates) > ApiAnalysisService.LLM_CANDIDATE_LIMIT:
            skip_reason = f"规则未命中 case {len(llm_candidates)} 个，超过 {ApiAnalysisService.LLM_CANDIDATE_LIMIT} 个 LLM 兜底限制"
            for item in llm_candidates:
                await ApiAnalysisDao.save_case_result(
                    task_id,
                    task.suite_key,
                    task.plan_key,
                    item["case_key"],
                    ApiAnalysisService._build_skipped_case_result(item, skip_reason),
                )
            await ApiAnalysisDao.insert_task_log(
                task_id,
                0,
                "llm_skipped",
                "success",
                skip_reason,
                len(llm_candidates),
                failed_count=len(llm_candidates),
            )
            await ApiAnalysisDao.update_task(
                task_id,
                status="success",
                processed_cases=failed_case_count,
                success_cases=rule_hit_count,
                failed_cases=0,
                llm_skipped_count=len(llm_candidates),
                unknown_count=len(llm_candidates),
                skip_reason=skip_reason,
                finished_at=_now_ms(),
            )
            return

        await ApiAnalysisDao.update_task(task_id, status="llm_running")
        llm_analyzed_count = 0
        unknown_count = 0
        llm_failed_count = 0
        input_tokens = 0
        output_tokens = 0

        for index, item in enumerate(llm_candidates, start=1):
            try:
                llm_result, usage = await ApiAnalysisService._call_llm_case_analysis(task.llm_key, item, task.trigger_user)
                llm_analyzed_count += 1
                input_tokens += int(usage.get("prompt_tokens") or 0)
                output_tokens += int(usage.get("completion_tokens") or 0)
                if not llm_result.get("failure_category") or llm_result.get("failure_category") in ("unknown", "未知问题"):
                    unknown_count += 1
                if llm_result.get("failure_category") == "误报" or llm_result.get("is_false_positive"):
                    false_positive_count += 1
                await ApiAnalysisDao.save_case_result(
                    task_id,
                    task.suite_key,
                    task.plan_key,
                    item["case_key"],
                    ApiAnalysisService._build_llm_case_result(item, llm_result),
                )
            except Exception as exc:
                llm_failed_count += 1
                unknown_count += 1
                await ApiAnalysisDao.save_case_result(
                    task_id,
                    task.suite_key,
                    task.plan_key,
                    item["case_key"],
                    {
                        **ApiAnalysisService._build_skipped_case_result(item, "LLM 分析失败"),
                        "analysis_status": "failed",
                        "error_message": str(exc),
                    },
                )

            if index % 20 == 0 or index == len(llm_candidates):
                await ApiAnalysisDao.update_task(
                    task_id,
                    processed_cases=rule_hit_count + llm_analyzed_count + llm_failed_count,
                    llm_analyzed_count=llm_analyzed_count,
                    unknown_count=unknown_count,
                    false_positive_count=false_positive_count,
                    failed_cases=llm_failed_count,
                )

        await ApiAnalysisDao.insert_task_log(
            task_id,
            0,
            "llm_completed",
            "success",
            f"LLM 兜底完成，分析 {llm_analyzed_count} 个，失败 {llm_failed_count} 个",
            len(llm_candidates),
            success_count=llm_analyzed_count,
            failed_count=llm_failed_count,
            input_tokens=input_tokens or None,
            output_tokens=output_tokens or None,
        )
        await ApiAnalysisDao.update_task(
            task_id,
            status="success" if llm_failed_count == 0 else "partial_failed",
            processed_cases=failed_case_count,
            success_cases=rule_hit_count + llm_analyzed_count,
            failed_cases=llm_failed_count,
            llm_analyzed_count=llm_analyzed_count,
            unknown_count=unknown_count,
            false_positive_count=false_positive_count,
            finished_at=_now_ms(),
        )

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
        first_failed_step = next((step for step in key_steps if step.get("is_first_failure")), None)
        raw_assertion_text = ApiAnalysisService._collect_raw_assertion_text(ordered_steps)
        return {
            "case_key": case_row.case_key,
            "case_status": "fail",
            "remarks": case_row.remarks,
            "sql": sql_text,
            "raw_assertion_text": raw_assertion_text,
            "total_steps": len(ordered_steps),
            "failed_steps_count": len(fail_indexes),
            "first_failed_step_id": first_failed_step.get("step_id") if first_failed_step else None,
            "first_failed_step_name": first_failed_step.get("step_name") if first_failed_step else None,
            "context_steps": key_steps,
            "other_failed_steps": other_failed_steps,
        }

    @staticmethod
    def _build_rule_case_result(payload: dict, rule_result) -> dict:
        return {
            "analysis_status": "success",
            "analysis_source": "rule",
            "failure_category": rule_result.failure_category,
            "failure_sub_category": rule_result.failure_sub_category,
            "failure_layer": rule_result.failure_layer,
            "summary": rule_result.summary,
            "confidence": rule_result.confidence,
            "tags_json": json.dumps(rule_result.tags, ensure_ascii=False),
            "evidence_json": json.dumps(rule_result.evidence, ensure_ascii=False),
            "repair_suggestions_json": json.dumps(rule_result.repair_suggestions, ensure_ascii=False),
            "has_sql": 1 if payload.get("sql") else 0,
            "is_false_positive": 1 if rule_result.is_false_positive else 0,
            "raw_assertion_text": payload.get("raw_assertion_text"),
            "extract_json": json.dumps(payload, ensure_ascii=False),
            "updated_at": _now_ms(),
        }

    @staticmethod
    def _build_skipped_case_result(payload: dict, skip_reason: str) -> dict:
        return {
            "analysis_status": "skipped",
            "analysis_source": "skipped",
            "failure_category": "未知问题",
            "failure_sub_category": "规则未命中",
            "failure_layer": "unknown",
            "summary": skip_reason,
            "confidence": 0.0,
            "tags_json": json.dumps(["规则未命中", "LLM未执行"], ensure_ascii=False),
            "evidence_json": json.dumps([], ensure_ascii=False),
            "repair_suggestions_json": json.dumps([], ensure_ascii=False),
            "has_sql": 1 if payload.get("sql") else 0,
            "is_false_positive": 0,
            "raw_assertion_text": payload.get("raw_assertion_text"),
            "skip_reason": skip_reason,
            "extract_json": json.dumps(payload, ensure_ascii=False),
            "updated_at": _now_ms(),
        }

    @staticmethod
    def _build_failed_case_result(payload: dict, stage: str, exc: Exception) -> dict:
        message = str(exc)
        return {
            "analysis_status": "failed",
            "analysis_source": "system",
            "failure_category": "分析失败",
            "failure_sub_category": stage,
            "failure_layer": "analysis",
            "summary": f"分析失败：{message[:300]}",
            "confidence": 0.0,
            "tags_json": json.dumps(["分析失败", stage], ensure_ascii=False),
            "evidence_json": json.dumps([], ensure_ascii=False),
            "repair_suggestions_json": json.dumps([], ensure_ascii=False),
            "has_sql": 1 if payload.get("sql") else 0,
            "is_false_positive": 0,
            "raw_assertion_text": payload.get("raw_assertion_text"),
            "extract_json": json.dumps(payload, ensure_ascii=False),
            "error_message": message,
            "updated_at": _now_ms(),
        }

    @staticmethod
    def _build_llm_case_result(payload: dict, llm_result: dict) -> dict:
        return {
            "analysis_status": "success",
            "analysis_source": "llm",
            "failure_category": llm_result.get("failure_category") or "未知问题",
            "failure_sub_category": llm_result.get("failure_sub_category"),
            "failure_layer": llm_result.get("failure_layer"),
            "summary": llm_result.get("summary"),
            "confidence": llm_result.get("confidence"),
            "tags_json": json.dumps(llm_result.get("tags", []), ensure_ascii=False),
            "evidence_json": json.dumps(llm_result.get("evidence", []), ensure_ascii=False),
            "repair_suggestions_json": json.dumps(llm_result.get("repair_suggestions", []), ensure_ascii=False),
            "has_sql": 1 if llm_result.get("has_sql") or payload.get("sql") else 0,
            "sql_analysis_status": llm_result.get("sql_analysis_status"),
            "sql_problem_summary": llm_result.get("sql_problem_summary"),
            "suggested_sql": llm_result.get("suggested_sql"),
            "suggested_sql_reason": llm_result.get("suggested_sql_reason"),
            "is_false_positive": 1 if llm_result.get("is_false_positive") else 0,
            "raw_assertion_text": payload.get("raw_assertion_text"),
            "extract_json": json.dumps(payload, ensure_ascii=False),
            "raw_llm_result": json.dumps(llm_result, ensure_ascii=False),
            "updated_at": _now_ms(),
        }

    @staticmethod
    def _collect_raw_assertion_text(steps: List[dict]) -> str:
        values = []
        for step in steps:
            raw = step.get("assert_res_details")
            if raw:
                values.append(str(raw))
        return "\n".join(values)[:6000]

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
    async def _build_llm_client(llm_key: Optional[str], user_key: Optional[str] = None) -> Tuple[AsyncOpenAI, dict]:
        llm_config = None
        if llm_key:
            llm_config = await LlmService.get_llm(llm_key)
        if not llm_config:
            llms = await LlmService.get_all_llm(user_key)
            enabled = [item for item in llms.get("llms", []) if item.get("is_enable") == 1]
            if not enabled:
                raise ValueError("未找到可用的启用模型配置")
            default_enabled = [item for item in enabled if item.get("is_default") == 1]
            llm_key = (default_enabled[0] if default_enabled else enabled[0])["llm_key"]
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
    async def _call_llm_case_analysis(llm_key: Optional[str], case_payload: dict, user_key: Optional[str] = None) -> Tuple[dict, dict]:
        client, config_dict = await ApiAnalysisService._build_llm_client(llm_key, user_key)
        system_prompt = (
            "你是接口自动化失败 case 分类助手。"
            "只分析一个失败 case，优先根据断言期望和真实返回判断。"
            "分类必须简短稳定，例如：SQL权限问题、权限提示不匹配、解析器错误、解析异常、数据库执行问题、上下文问题、误报、断言不匹配、未知问题。"
            "如果属于解析器错误，failure_sub_category 可以使用：解析器错误、解析异常、G4解析异常、ANTLR解析异常、AST构建失败、Lexer异常、Parser异常。"
            "如果提取值为空数组或空字符串导致断言失败，优先归为误报。"
            "返回单个 JSON 对象，必须包含 case_key、failure_category、failure_sub_category、failure_layer、summary、confidence、tags、"
            "evidence、repair_suggestions、has_sql、is_false_positive、sql_analysis_status、sql_problem_summary、suggested_sql、suggested_sql_reason。"
            "不要输出 markdown，不要输出额外说明。"
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(case_payload, ensure_ascii=False)},
        ]
        completion = await client.chat.completions.create(
            model=config_dict.get("model"),
            messages=messages,
            temperature=config_dict.get("temperature", 0.2),
            stream=False,
        )
        content = completion.choices[0].message.content.strip()
        parsed = ApiAnalysisService._parse_llm_json_result(content)
        usage = {
            "prompt_tokens": getattr(completion.usage, "prompt_tokens", None) if getattr(completion, "usage", None) else None,
            "completion_tokens": getattr(completion.usage, "completion_tokens", None) if getattr(completion, "usage", None) else None,
        }
        if not parsed:
            raise ValueError("模型未返回结构化结果")
        return parsed[0], usage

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
