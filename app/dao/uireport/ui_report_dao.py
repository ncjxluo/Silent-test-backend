# -*- coding: utf-8 -*-

from typing import List

from elasticsearch.helpers import async_bulk
from sqlalchemy import Integer, case, cast, func, update
from sqlmodel import and_, desc, select

from app.core.db import async_session
from app.core.es import es
from app.models.str_test_case import StrTestCase
from app.models.str_test_plan import StrTestPlan
from app.models.str_test_suite import StrTestSuite
from app.schemas.uireport.ui_report_schema import UiRunnerResult


class UiReportDao:
    @staticmethod
    async def submit_runner_result(result: UiRunnerResult):
        async with async_session() as session:
            case_rows = []
            es_actions = []
            for case_item in result.cases:
                case_status = 0 if case_item.status == "passed" else 1
                old_case_result = await session.execute(select(StrTestCase).where(and_(
                    StrTestCase.suite_key == result.suite_key,
                    StrTestCase.plan_key == result.plan_key,
                    StrTestCase.case_key == case_item.case_key
                )))
                old_case = old_case_result.scalars().first()
                if old_case:
                    old_case.case_status = case_status
                    old_case.remarks = case_item.error_message
                    session.add(old_case)
                else:
                    case_rows.append(StrTestCase(
                        suite_key=result.suite_key,
                        plan_key=result.plan_key,
                        case_key=case_item.case_key,
                        case_status=case_status,
                        remarks=case_item.error_message
                    ))
                if not case_item.steps:
                    case_item.steps = []
                for idx, step in enumerate(case_item.steps, start=1):
                    artifacts = step.artifacts or case_item.artifacts or {}
                    es_actions.append({
                        "_index": "str_ui_test_case_step",
                        "_source": {
                            "suite_key": result.suite_key,
                            "plan_key": result.plan_key,
                            "case_key": case_item.case_key,
                            "case_name": case_item.case_name,
                            "step_id": step.step_id or str(idx),
                            "step_name": step.step_name,
                            "status": step.status,
                            "duration_ms": step.duration_ms,
                            "error_message": step.error_message,
                            "case_status": case_status,
                            "case_duration_ms": case_item.duration_ms,
                            "case_artifacts": case_item.artifacts,
                            "screenshot_url": artifacts.get("screenshot"),
                            "video_url": artifacts.get("video"),
                            "trace_url": artifacts.get("trace"),
                            "html_report_url": artifacts.get("htmlReport"),
                        }
                    })
                if not case_item.steps:
                    es_actions.append({
                        "_index": "str_ui_test_case_step",
                        "_source": {
                            "suite_key": result.suite_key,
                            "plan_key": result.plan_key,
                            "case_key": case_item.case_key,
                            "case_name": case_item.case_name,
                            "step_id": "1",
                            "step_name": case_item.case_name,
                            "status": case_item.status,
                            "duration_ms": case_item.duration_ms,
                            "error_message": case_item.error_message,
                            "case_status": case_status,
                            "case_duration_ms": case_item.duration_ms,
                            "case_artifacts": case_item.artifacts,
                            "screenshot_url": case_item.artifacts.get("screenshot"),
                            "video_url": case_item.artifacts.get("video"),
                            "trace_url": case_item.artifacts.get("trace"),
                            "html_report_url": case_item.artifacts.get("htmlReport"),
                        }
                    })
            if case_rows:
                session.add_all(case_rows)
            await session.execute(update(StrTestPlan).where(and_(
                StrTestPlan.suite_key == result.suite_key,
                StrTestPlan.plan_key == result.plan_key
            )).values(status="finish"))
            await session.execute(update(StrTestSuite).where(
                StrTestSuite.suite_key == result.suite_key
            ).values(status="finish"))
            await session.commit()
            if es_actions:
                await async_bulk(es, es_actions)
        return {"msg": "提交成功"}

    @staticmethod
    async def get_suites():
        async with async_session() as session:
            query = select(
                StrTestSuite.suite_key,
                StrTestSuite.suite_name,
                StrTestSuite.status,
                func.coalesce(func.sum(cast(StrTestPlan.plan_task_sum, Integer)), 0).label("plan_task_sum"),
                StrTestSuite.created_at,
                StrTestSuite.updated_at,
                func.round(
                    func.sum(case((StrTestPlan.status == "finish", 1), else_=0)) / func.count(StrTestPlan.plan_key) * 100,
                    2
                ).label("progress")
            ).join(StrTestPlan, StrTestSuite.suite_key == StrTestPlan.suite_key, isouter=True).where(
                StrTestSuite.type == "ui"
            ).group_by(
                StrTestSuite.suite_key,
                StrTestSuite.suite_name,
                StrTestSuite.status,
                StrTestSuite.created_at,
                StrTestSuite.updated_at
            ).order_by(desc(StrTestSuite.created_at))
            result = await session.execute(query)
            return result.mappings().all()

    @staticmethod
    async def get_plans(suite_key: str, current_page: int, current_count: int, plan_name: str = None):
        async with async_session() as session:
            query = select(
                StrTestPlan.suite_key,
                StrTestPlan.plan_key,
                StrTestPlan.plan_name,
                StrTestPlan.plan_task_sum,
                StrTestPlan.case_content,
                func.count(StrTestCase.case_key).label("executed_case_num"),
                func.sum(case((StrTestCase.case_status == 1, 1), else_=0)).label("failed_case_num"),
                StrTestPlan.status,
                StrTestPlan.created_at,
                StrTestPlan.updated_at
            ).join(
                StrTestCase,
                and_(StrTestPlan.suite_key == StrTestCase.suite_key, StrTestPlan.plan_key == StrTestCase.plan_key),
                isouter=True
            ).where(StrTestPlan.suite_key == suite_key)
            count_query = select(func.count(StrTestPlan.id)).where(StrTestPlan.suite_key == suite_key)
            if plan_name:
                query = query.where(StrTestPlan.plan_name.ilike(f"%{plan_name}%"))
                count_query = count_query.where(StrTestPlan.plan_name.ilike(f"%{plan_name}%"))
            query = query.group_by(
                StrTestPlan.suite_key,
                StrTestPlan.plan_key,
                StrTestPlan.plan_name,
                StrTestPlan.plan_task_sum,
                StrTestPlan.case_content,
                StrTestPlan.status,
                StrTestPlan.created_at,
                StrTestPlan.updated_at
            ).order_by(desc(StrTestPlan.created_at)).offset(
                (current_page - 1) * current_count
            ).limit(current_count)
            result = await session.execute(query)
            count_result = await session.execute(count_query)
            return result.mappings().all(), count_result.one()[0]

    @staticmethod
    async def get_cases(suite_key: str, plan_key: str, current_page: int, current_count: int, status: str = None):
        async with async_session() as session:
            query = select(StrTestCase).where(and_(
                StrTestCase.suite_key == suite_key,
                StrTestCase.plan_key == plan_key
            ))
            count_query = select(func.count(StrTestCase.case_key)).where(and_(
                StrTestCase.suite_key == suite_key,
                StrTestCase.plan_key == plan_key
            ))
            if status in ["0", "1"]:
                query = query.where(StrTestCase.case_status == int(status))
                count_query = count_query.where(StrTestCase.case_status == int(status))
            query = query.order_by(StrTestCase.created_at).offset((current_page - 1) * current_count).limit(current_count)
            result = await session.execute(query)
            count_result = await session.execute(count_query)
            cases = result.scalars().all()
        return cases, count_result.one()[0]

    @staticmethod
    async def get_case_steps(suite_key: str, plan_key: str, case_keys: List[str]):
        if not case_keys:
            return []
        body = {
            "query": {
                "bool": {
                    "must": [
                        {"match_phrase": {"suite_key": suite_key}},
                        {"match_phrase": {"plan_key": plan_key}},
                        {
                            "bool": {
                                "should": [
                                    {"match_phrase": {"case_key": case_key}}
                                    for case_key in case_keys
                                ],
                                "minimum_should_match": 1
                            }
                        }
                    ]
                }
            },
            "sort": [{"case_key": "asc"}, {"step_id": "asc"}],
            "size": 10000
        }
        resp = await es.search(index="str_ui_test_case_step*", body=body)
        return [hit["_source"] for hit in resp["hits"]["hits"]]
