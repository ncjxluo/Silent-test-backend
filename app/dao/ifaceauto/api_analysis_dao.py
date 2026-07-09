# -*- coding: utf-8 -*-

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, desc, func, update
from sqlmodel import select

from app.core.db import async_session
from app.models.str_api_analysis_case_result import StrApiAnalysisCaseResult
from app.models.str_api_analysis_task import StrApiAnalysisTask
from app.models.str_api_analysis_task_log import StrApiAnalysisTaskLog
from app.models.str_test_case import StrTestCase


def _now_ms() -> int:
    return int(datetime.now().timestamp() * 1000)


class ApiAnalysisDao:
    @staticmethod
    async def create_task(suite_key: str, plan_key: str, plan_name: Optional[str], trigger_user: str, llm_key: Optional[str]):
        async with async_session() as session:
            task = StrApiAnalysisTask(
                suite_key=suite_key,
                plan_key=plan_key,
                plan_name=plan_name,
                trigger_user=trigger_user,
                llm_key=llm_key,
            )
            session.add(task)
            await session.commit()
            await session.refresh(task)
            return task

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
            result = StrApiAnalysisCaseResult(
                task_id=task_id,
                suite_key=suite_key,
                plan_key=plan_key,
                case_key=case_key,
                **data,
            )
            session.add(result)
            await session.commit()
            await session.refresh(result)
            return result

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
                .order_by(desc("count"))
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
