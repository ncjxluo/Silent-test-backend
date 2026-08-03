# -*- coding: utf-8 -*-

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, case, desc, func, update
from sqlmodel import select

from app.core.db import async_session
from app.models.str_api_analysis_case_result import StrApiAnalysisCaseResult
from app.models.str_api_analysis_task import StrApiAnalysisTask
from app.models.str_api_analysis_task_log import StrApiAnalysisTaskLog
from app.models.str_test_case import StrTestCase
from app.models.str_test_plan import StrTestPlan
from app.models.str_test_suite import StrTestSuite


def _now_ms() -> int:
    return int(datetime.now().timestamp() * 1000)


class ApiAnalysisDao:
    PLAN_CASE_ANALYSIS_TASK_TYPE = "api_plan_case_analysis"

    @staticmethod
    async def create_task(
        suite_key: str,
        plan_key: str,
        plan_name: Optional[str],
        trigger_user: str,
        llm_key: Optional[str],
        task_type: str = "manual_plan_analysis",
    ):
        async with async_session() as session:
            task = StrApiAnalysisTask(
                suite_key=suite_key,
                plan_key=plan_key,
                plan_name=plan_name,
                trigger_user=trigger_user,
                llm_key=llm_key,
                task_type=task_type,
            )
            session.add(task)
            await session.commit()
            await session.refresh(task)
            return task

    @staticmethod
    async def get_or_create_plan_analysis_task(suite_key: str, plan_key: str, plan_name: Optional[str], trigger_user: str):
        async with async_session() as session:
            result = await session.execute(
                select(StrApiAnalysisTask)
                .where(
                    and_(
                        StrApiAnalysisTask.suite_key == suite_key,
                        StrApiAnalysisTask.plan_key == plan_key,
                        StrApiAnalysisTask.task_type == ApiAnalysisDao.PLAN_CASE_ANALYSIS_TASK_TYPE,
                        (
                            StrApiAnalysisTask.status.in_(["pending", "rule_running", "rule_completed", "llm_running"])
                            | (
                                StrApiAnalysisTask.status.in_(["success", "partial_failed"])
                                & (StrApiAnalysisTask.failed_case_count > 0)
                            )
                        ),
                    )
                )
                .order_by(desc(StrApiAnalysisTask.id))
                .limit(1)
            )
            task = result.scalar_one_or_none()
            if task:
                return task, False

            task = StrApiAnalysisTask(
                suite_key=suite_key,
                plan_key=plan_key,
                plan_name=plan_name,
                trigger_user=trigger_user,
                task_type=ApiAnalysisDao.PLAN_CASE_ANALYSIS_TASK_TYPE,
                status="pending",
            )
            session.add(task)
            await session.commit()
            await session.refresh(task)
            return task, True

    @staticmethod
    async def list_finished_plans_without_analysis(limit: int = 20):
        async with async_session() as session:
            query = (
                select(
                    StrTestPlan.suite_key,
                    StrTestPlan.plan_key,
                    StrTestPlan.plan_name,
                    StrTestSuite.user_key.label("trigger_user"),
                )
                .join(StrTestSuite, StrTestPlan.suite_key == StrTestSuite.suite_key)
                .where(
                    and_(
                        StrTestSuite.type == "api",
                        func.coalesce(StrTestSuite.suite_type, "report") == "report",
                        StrTestPlan.status == "finish",
                        select(StrTestCase.id)
                        .where(
                            and_(
                                StrTestCase.suite_key == StrTestPlan.suite_key,
                                StrTestCase.plan_key == StrTestPlan.plan_key,
                                StrTestCase.case_status == 1,
                            )
                        )
                        .exists(),
                        ~select(StrApiAnalysisTask.id)
                        .where(
                            and_(
                                StrApiAnalysisTask.suite_key == StrTestPlan.suite_key,
                                StrApiAnalysisTask.plan_key == StrTestPlan.plan_key,
                                StrApiAnalysisTask.task_type == ApiAnalysisDao.PLAN_CASE_ANALYSIS_TASK_TYPE,
                                (
                                    StrApiAnalysisTask.status.in_(["pending", "rule_running", "rule_completed", "llm_running"])
                                    | (
                                        StrApiAnalysisTask.status.in_(["success", "partial_failed"])
                                        & (StrApiAnalysisTask.failed_case_count > 0)
                                    )
                                ),
                            )
                        )
                        .exists(),
                    )
                )
                .order_by(StrTestPlan.updated_at)
                .limit(limit)
            )
            result = await session.execute(query)
            return result.mappings().all()

    @staticmethod
    async def list_finished_plans_with_failed_cases(limit: int = 50):
        async with async_session() as session:
            query = (
                select(
                    StrTestPlan.suite_key,
                    StrTestPlan.plan_key,
                    StrTestPlan.plan_name,
                    StrTestSuite.user_key.label("trigger_user"),
                )
                .join(StrTestSuite, StrTestPlan.suite_key == StrTestSuite.suite_key)
                .where(
                    and_(
                        StrTestSuite.type == "api",
                        func.coalesce(StrTestSuite.suite_type, "report") == "report",
                        StrTestPlan.status == "finish",
                        select(StrTestCase.id)
                        .where(
                            and_(
                                StrTestCase.suite_key == StrTestPlan.suite_key,
                                StrTestCase.plan_key == StrTestPlan.plan_key,
                                StrTestCase.case_status == 1,
                            )
                        )
                        .exists(),
                    )
                )
                .order_by(desc(StrTestPlan.updated_at))
                .limit(limit)
            )
            result = await session.execute(query)
            return result.mappings().all()

    @staticmethod
    async def get_unanalyzed_failed_case_rows(suite_key: str, plan_key: str, limit: int = 200):
        async with async_session() as session:
            result = await session.execute(
                select(StrTestCase)
                .where(
                    and_(
                        StrTestCase.suite_key == suite_key,
                        StrTestCase.plan_key == plan_key,
                        StrTestCase.case_status == 1,
                        ~select(StrApiAnalysisCaseResult.id)
                        .where(
                            and_(
                                StrApiAnalysisCaseResult.suite_key == StrTestCase.suite_key,
                                StrApiAnalysisCaseResult.plan_key == StrTestCase.plan_key,
                                StrApiAnalysisCaseResult.case_key == StrTestCase.case_key,
                            )
                        )
                        .exists(),
                    )
                )
                .order_by(StrTestCase.created_at)
                .limit(limit)
            )
            return result.scalars().all()

    @staticmethod
    async def get_case_row(suite_key: str, plan_key: str, case_key: str):
        async with async_session() as session:
            result = await session.execute(
                select(StrTestCase)
                .where(
                    and_(
                        StrTestCase.suite_key == suite_key,
                        StrTestCase.plan_key == plan_key,
                        StrTestCase.case_key == case_key,
                    )
                )
                .limit(1)
            )
            return result.scalar_one_or_none()

    @staticmethod
    async def get_plan_analysis_progress(suite_key: str, plan_key: str):
        async with async_session() as session:
            failed_result = await session.execute(
                select(func.count(StrTestCase.id))
                .where(
                    and_(
                        StrTestCase.suite_key == suite_key,
                        StrTestCase.plan_key == plan_key,
                        StrTestCase.case_status == 1,
                    )
                )
            )
            result_stats = await session.execute(
                select(
                    func.count(StrApiAnalysisCaseResult.id).label("processed_cases"),
                    func.coalesce(func.sum(case((StrApiAnalysisCaseResult.analysis_status == "failed", 1), else_=0)), 0).label("failed_cases"),
                    func.coalesce(func.sum(case((StrApiAnalysisCaseResult.analysis_status != "failed", 1), else_=0)), 0).label("success_cases"),
                    func.coalesce(func.sum(case((StrApiAnalysisCaseResult.analysis_source == "rule", 1), else_=0)), 0).label("rule_hit_count"),
                    func.coalesce(func.sum(case((StrApiAnalysisCaseResult.analysis_source == "llm", 1), else_=0)), 0).label("llm_analyzed_count"),
                    func.coalesce(func.sum(case((StrApiAnalysisCaseResult.analysis_source == "skipped", 1), else_=0)), 0).label("llm_skipped_count"),
                    func.coalesce(func.sum(case((StrApiAnalysisCaseResult.failure_category == "未知问题", 1), else_=0)), 0).label("unknown_count"),
                    func.coalesce(func.sum(case((StrApiAnalysisCaseResult.is_false_positive == 1, 1), else_=0)), 0).label("false_positive_count"),
                )
                .where(
                    and_(
                        StrApiAnalysisCaseResult.suite_key == suite_key,
                        StrApiAnalysisCaseResult.plan_key == plan_key,
                    )
                )
            )
            failed_case_count = failed_result.one()[0] or 0
            stats = dict(result_stats.mappings().first() or {})
        stats["failed_case_count"] = int(failed_case_count)
        return stats

    @staticmethod
    async def get_pending_plan_analysis_task():
        async with async_session() as session:
            result = await session.execute(
                select(StrApiAnalysisTask)
                .where(
                    and_(
                        StrApiAnalysisTask.task_type == ApiAnalysisDao.PLAN_CASE_ANALYSIS_TASK_TYPE,
                        StrApiAnalysisTask.status == "pending",
                    )
                )
                .order_by(StrApiAnalysisTask.id)
                .limit(1)
            )
            return result.scalar_one_or_none()

    @staticmethod
    async def get_task(task_id: int):
        async with async_session() as session:
            result = await session.execute(select(StrApiAnalysisTask).where(StrApiAnalysisTask.id == task_id))
            return result.scalar_one_or_none()

    @staticmethod
    async def get_latest_task(suite_key: str, plan_key: str):
        async with async_session() as session:
            result = await session.execute(
                select(StrApiAnalysisTask)
                .where(and_(StrApiAnalysisTask.suite_key == suite_key, StrApiAnalysisTask.plan_key == plan_key))
                .order_by(desc(StrApiAnalysisTask.id))
                .limit(1)
            )
            return result.scalar_one_or_none()

    @staticmethod
    async def update_task(task_id: int, **values):
        values["updated_at"] = _now_ms()
        async with async_session() as session:
            await session.execute(update(StrApiAnalysisTask).where(StrApiAnalysisTask.id == task_id).values(**values))
            await session.commit()

    @staticmethod
    async def insert_task_log(
        task_id: int,
        batch_no: int,
        stage: str,
        status: str,
        message: str,
        case_count: int = 0,
        success_count: int = 0,
        failed_count: int = 0,
        input_tokens: Optional[int] = None,
        output_tokens: Optional[int] = None,
    ):
        async with async_session() as session:
            log = StrApiAnalysisTaskLog(
                task_id=task_id,
                batch_no=batch_no,
                stage=stage,
                status=status,
                message=message,
                case_count=case_count,
                success_count=success_count,
                failed_count=failed_count,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            )
            session.add(log)
            await session.commit()
            await session.refresh(log)
            return log

    @staticmethod
    async def save_case_result(task_id: int, suite_key: str, plan_key: str, case_key: str, data: Dict[str, Any]):
        async with async_session() as session:
            exists_result = await session.execute(
                select(StrApiAnalysisCaseResult)
                .where(
                    and_(
                        StrApiAnalysisCaseResult.suite_key == suite_key,
                        StrApiAnalysisCaseResult.plan_key == plan_key,
                        StrApiAnalysisCaseResult.case_key == case_key,
                    )
                )
                .order_by(desc(StrApiAnalysisCaseResult.id))
                .limit(1)
            )
            result = exists_result.scalar_one_or_none()
            if result:
                result.task_id = task_id
                for key, value in data.items():
                    setattr(result, key, value)
            else:
                result = StrApiAnalysisCaseResult(
                    task_id=task_id,
                    suite_key=suite_key,
                    plan_key=plan_key,
                    case_key=case_key,
                    **data,
                )
            result.updated_at = data.get("updated_at") or _now_ms()
            session.add(result)
            await session.commit()
            await session.refresh(result)
            return result

    @staticmethod
    async def get_plan_analysis_aggregate(
        suite_key: str,
        plan_keys: List[str],
        plan_failed_map: Optional[Dict[str, int]] = None,
    ):
        if not plan_keys:
            return {}
        async with async_session() as session:
            task_result = await session.execute(
                select(StrApiAnalysisTask)
                .where(
                    and_(
                        StrApiAnalysisTask.suite_key == suite_key,
                        StrApiAnalysisTask.plan_key.in_(plan_keys),
                        StrApiAnalysisTask.task_type == ApiAnalysisDao.PLAN_CASE_ANALYSIS_TASK_TYPE,
                    )
                )
                .order_by(desc(StrApiAnalysisTask.id))
            )
            task_map = {}
            task_rank = {
                "success": 5,
                "partial_failed": 4,
                "llm_running": 3,
                "rule_completed": 3,
                "rule_running": 2,
                "pending": 1,
                "failed": 0,
            }
            for task in task_result.scalars().all():
                current = task_map.get(task.plan_key)
                task_score = (task_rank.get(task.status, 0), task.failed_case_count or 0, task.id or 0)
                current_score = (
                    task_rank.get(current.status, 0),
                    current.failed_case_count or 0,
                    current.id or 0,
                ) if current else None
                if current is None or task_score > current_score:
                    task_map[task.plan_key] = task

            category_result = await session.execute(
                select(
                    StrApiAnalysisCaseResult.plan_key,
                    func.coalesce(func.nullif(StrApiAnalysisCaseResult.failure_category, ""), "未知问题").label("category"),
                    func.count(StrApiAnalysisCaseResult.id).label("count"),
                )
                .where(
                    and_(
                        StrApiAnalysisCaseResult.suite_key == suite_key,
                        StrApiAnalysisCaseResult.plan_key.in_(plan_keys),
                    )
                )
                .group_by(
                    StrApiAnalysisCaseResult.plan_key,
                    func.coalesce(func.nullif(StrApiAnalysisCaseResult.failure_category, ""), "未知问题"),
                )
            )
            category_map: Dict[str, List[dict]] = {}
            for row in category_result.mappings().all():
                category_map.setdefault(row["plan_key"], []).append({"category": row["category"], "count": row["count"]})

            source_result = await session.execute(
                select(
                    StrApiAnalysisCaseResult.plan_key,
                    func.coalesce(StrApiAnalysisCaseResult.analysis_source, "unknown").label("source"),
                    func.count(StrApiAnalysisCaseResult.id).label("count"),
                )
                .where(
                    and_(
                        StrApiAnalysisCaseResult.suite_key == suite_key,
                        StrApiAnalysisCaseResult.plan_key.in_(plan_keys),
                    )
                )
                .group_by(StrApiAnalysisCaseResult.plan_key, StrApiAnalysisCaseResult.analysis_source)
            )
            source_map: Dict[str, Dict[str, int]] = {}
            for row in source_result.mappings().all():
                source_map.setdefault(row["plan_key"], {})[row["source"]] = row["count"]

        result_map = {}
        plan_failed_map = plan_failed_map or {}
        for plan_key in plan_keys:
            task = task_map.get(plan_key)
            categories = sorted(category_map.get(plan_key, []), key=lambda item: item["count"], reverse=True)
            main = categories[0] if categories else None
            unknown_count = task.unknown_count if task else 0
            llm_skipped_count = task.llm_skipped_count if task else 0
            sources = source_map.get(plan_key, {})
            rule_hit_count = sources.get("rule", task.rule_hit_count if task else 0)
            llm_analyzed_count = sources.get("llm", task.llm_analyzed_count if task else 0)
            analysis_failed_count = sources.get("system", 0)
            skipped_count = sources.get("skipped", llm_skipped_count)
            analyzed_count = sum(sources.values())
            failed_case_count = int(plan_failed_map.get(plan_key) or (task.failed_case_count if task else 0) or 0)
            if failed_case_count == 0:
                summary = "无失败 case"
            elif not task:
                summary = "等待分析"
            elif task.status in ["pending", "rule_running", "rule_completed", "llm_running"]:
                summary = f"已分析 {analyzed_count}/{failed_case_count}"
            else:
                summary = "已分析完成"
            result_map[plan_key] = {
                "analysis_status": task.status if task else None,
                "failed_case_count": failed_case_count,
                "rule_hit_count": rule_hit_count,
                "llm_candidate_count": task.llm_candidate_count if task else 0,
                "llm_analyzed_count": llm_analyzed_count,
                "llm_skipped_count": skipped_count,
                "unknown_count": unknown_count,
                "false_positive_count": task.false_positive_count if task else 0,
                "analysis_failed_count": analysis_failed_count,
                "analysis_processed_count": analyzed_count,
                "main_failure_category": main["category"] if main else None,
                "main_failure_count": main["count"] if main else 0,
                "failure_summary": summary,
                "category_stats": categories,
            }
        return result_map

    @staticmethod
    def _analysis_status_text(status: Optional[str]) -> str:
        return {
            "pending": "排队中",
            "rule_running": "规则分析中",
            "rule_completed": "等待LLM兜底",
            "llm_running": "LLM分析中",
        }.get(status or "", "处理中")

    @staticmethod
    async def get_suite_analysis_aggregate(suite_key: str):
        async with async_session() as session:
            failed_case_result = await session.execute(
                select(func.count(StrTestCase.id))
                .where(
                    and_(
                        StrTestCase.suite_key == suite_key,
                        StrTestCase.case_status == 1,
                    )
                )
            )
            result_stats = await session.execute(
                select(
                    func.count(StrApiAnalysisCaseResult.id).label("analyzed_case_count"),
                    func.coalesce(func.sum(case((StrApiAnalysisCaseResult.analysis_status == "failed", 1), else_=0)), 0).label("analysis_failed_count"),
                    func.coalesce(func.sum(case((func.coalesce(func.nullif(StrApiAnalysisCaseResult.failure_category, ""), "未知问题") == "未知问题", 1), else_=0)), 0).label("unknown_count"),
                    func.coalesce(func.sum(case((StrApiAnalysisCaseResult.is_false_positive == 1, 1), else_=0)), 0).label("false_positive_count"),
                )
                .where(StrApiAnalysisCaseResult.suite_key == suite_key)
            )
            task_result = await session.execute(
                select(
                    func.count(StrApiAnalysisTask.id).label("task_count"),
                    func.coalesce(
                        func.sum(
                            case(
                                (StrApiAnalysisTask.status.in_(["pending", "rule_running", "rule_completed", "llm_running"]), 1),
                                else_=0,
                            )
                        ),
                        0,
                    ).label("running_count"),
                )
                .where(
                    and_(
                        StrApiAnalysisTask.suite_key == suite_key,
                        StrApiAnalysisTask.task_type == ApiAnalysisDao.PLAN_CASE_ANALYSIS_TASK_TYPE,
                    )
                )
            )
            task_stats = dict(task_result.mappings().first() or {})
            result_stat_map = dict(result_stats.mappings().first() or {})
            failed_case_count = int(failed_case_result.one()[0] or 0)
            analyzed_case_count = int(result_stat_map.get("analyzed_case_count") or 0)
            category_result = await session.execute(
                select(
                    func.coalesce(func.nullif(StrApiAnalysisCaseResult.failure_category, ""), "未知问题").label("category"),
                    func.count(StrApiAnalysisCaseResult.id).label("count"),
                    func.count(func.distinct(StrApiAnalysisCaseResult.plan_key)).label("plan_count"),
                )
                .where(StrApiAnalysisCaseResult.suite_key == suite_key)
                .group_by(func.coalesce(func.nullif(StrApiAnalysisCaseResult.failure_category, ""), "未知问题"))
                .order_by(desc(func.count(StrApiAnalysisCaseResult.id)))
            )
            categories = [dict(row) for row in category_result.mappings().all()]

        total = sum(item["count"] for item in categories) or 0
        category_stats = [
            {
                **item,
                "percent": round(item["count"] / total * 100, 2) if total else 0,
            }
            for item in categories
        ]
        top_text = "、".join([f"{item['category']} {item['count']} 个" for item in category_stats[:3]])
        if failed_case_count == 0:
            overview_text = "当前 suite 无失败 case，未触发失败分析。"
            analysis_status = "success"
        elif analyzed_case_count == 0:
            overview_text = f"当前 suite 共有 {failed_case_count} 个失败 case，等待分析。"
            analysis_status = "not_started"
        elif analyzed_case_count < failed_case_count:
            overview_text = f"当前 suite 共有 {failed_case_count} 个失败 case，已分析 {analyzed_case_count} 个，分析中。"
            analysis_status = "analyzing"
            if top_text:
                overview_text += f"当前已识别主要问题为 {top_text}。"
        else:
            analysis_status = "success"
            overview_text = f"失败 case 已全部分析完成。"
            if top_text:
                overview_text += f"主要问题集中在 {top_text}。"
        return {
            **task_stats,
            **result_stat_map,
            "failed_case_count": failed_case_count,
            "analyzed_case_count": analyzed_case_count,
            "analysis_status": analysis_status,
            "analysis_overview_text": overview_text,
            "category_stats": category_stats,
        }

    @staticmethod
    async def get_task_logs(task_id: int):
        async with async_session() as session:
            result = await session.execute(
                select(StrApiAnalysisTaskLog)
                .where(StrApiAnalysisTaskLog.task_id == task_id)
                .order_by(desc(StrApiAnalysisTaskLog.id))
            )
            return result.scalars().all()

    @staticmethod
    async def get_task_cases(
        task_id: int,
        current_page: int,
        current_count: int,
        case_key: Optional[str] = None,
        analysis_status: Optional[str] = None,
        failure_category: Optional[str] = None,
    ):
        async with async_session() as session:
            query = select(StrApiAnalysisCaseResult).where(StrApiAnalysisCaseResult.task_id == task_id)
            count_query = select(func.count(StrApiAnalysisCaseResult.id)).where(StrApiAnalysisCaseResult.task_id == task_id)
            if case_key:
                query = query.where(StrApiAnalysisCaseResult.case_key.ilike(f"%{case_key}%"))
                count_query = count_query.where(StrApiAnalysisCaseResult.case_key.ilike(f"%{case_key}%"))
            if analysis_status:
                query = query.where(StrApiAnalysisCaseResult.analysis_status == analysis_status)
                count_query = count_query.where(StrApiAnalysisCaseResult.analysis_status == analysis_status)
            if failure_category:
                query = query.where(StrApiAnalysisCaseResult.failure_category == failure_category)
                count_query = count_query.where(StrApiAnalysisCaseResult.failure_category == failure_category)

            total_count = (await session.execute(count_query)).one()[0]
            result = await session.execute(
                query.order_by(desc(StrApiAnalysisCaseResult.updated_at))
                .offset((current_page - 1) * current_count)
                .limit(current_count)
            )
            return total_count, result.scalars().all()

    @staticmethod
    async def get_case_detail(case_key: str, suite_key: Optional[str] = None, plan_key: Optional[str] = None):
        async with async_session() as session:
            query = select(StrApiAnalysisCaseResult).where(StrApiAnalysisCaseResult.case_key == case_key)
            if suite_key:
                query = query.where(StrApiAnalysisCaseResult.suite_key == suite_key)
            if plan_key:
                query = query.where(StrApiAnalysisCaseResult.plan_key == plan_key)
            result = await session.execute(query.order_by(desc(StrApiAnalysisCaseResult.id)).limit(1))
            return result.scalar_one_or_none()

    @staticmethod
    async def get_task_category_stats(task_id: int):
        async with async_session() as session:
            result = await session.execute(
                select(
                    func.coalesce(StrApiAnalysisCaseResult.failure_category, "unknown").label("name"),
                    func.count(StrApiAnalysisCaseResult.id).label("count"),
                )
                .where(StrApiAnalysisCaseResult.task_id == task_id)
                .group_by(StrApiAnalysisCaseResult.failure_category)
                .order_by(desc(func.count(StrApiAnalysisCaseResult.id)))
            )
            return result.mappings().all()

    @staticmethod
    async def get_failed_case_rows(suite_key: str, plan_key: str):
        async with async_session() as session:
            result = await session.execute(
                select(StrTestCase)
                .where(
                    and_(
                        StrTestCase.suite_key == suite_key,
                        StrTestCase.plan_key == plan_key,
                        StrTestCase.case_status == 1,
                    )
                )
                .order_by(StrTestCase.created_at)
            )
            return result.scalars().all()
