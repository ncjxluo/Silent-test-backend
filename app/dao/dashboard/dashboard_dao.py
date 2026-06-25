# -*- coding: utf-8 -*-
# @Description : 工作台统计数据访问

from datetime import datetime, timedelta

from sqlmodel import select, func, desc

from app.core.db import async_session
from app.models.str_api_document import StrApiDocument
from app.models.str_api_test_case import StrApiTestCase
from app.models.str_test_case import StrTestCase
from app.models.str_test_suite import StrTestSuite


class DashboardDao:

    @staticmethod
    async def get_iface_automation_statistics() -> dict:
        start_time = int((datetime.now() - timedelta(days=1)).timestamp() * 1000)

        async with async_session() as session:
            interface_count_result = await session.execute(
                select(func.count(StrApiDocument.doc_key)).where(StrApiDocument.is_delete == 0)
            )
            case_count_result = await session.execute(
                select(func.count(StrApiTestCase.case_key)).where(StrApiTestCase.is_delete == 0)
            )
            task_count_result = await session.execute(
                select(func.count(StrTestSuite.id)).where(StrTestSuite.type == "api")
            )
            recent_api_suites = select(
                StrTestSuite.suite_key,
                StrTestSuite.suite_name,
            ).where(
                StrTestSuite.type == "api",
                StrTestSuite.created_at >= start_time,
            ).subquery()
            bug_count_expr = func.count(StrTestCase.id)
            bug_statistics_result = await session.execute(
                select(
                    recent_api_suites.c.suite_name.label("name"),
                    bug_count_expr.label("value"),
                ).select_from(
                    recent_api_suites
                ).join(
                    StrTestCase,
                    recent_api_suites.c.suite_key == StrTestCase.suite_key,
                ).where(
                    StrTestCase.case_status == 1,
                ).group_by(
                    recent_api_suites.c.suite_key,
                    recent_api_suites.c.suite_name,
                ).order_by(
                    desc(bug_count_expr),
                )
            )
            bug_statistics = [dict(item) for item in bug_statistics_result.mappings().all()]
            recent_day_bug_count = sum(item["value"] for item in bug_statistics)
            bug_pie_data = bug_statistics[:8]
            other_bug_count = sum(item["value"] for item in bug_statistics[8:])
            if other_bug_count > 0:
                bug_pie_data.append({"name": "其他", "value": other_bug_count})

            return {
                "managed_interface_count": interface_count_result.scalar() or 0,
                "managed_case_count": case_count_result.scalar() or 0,
                "execution_task_count": task_count_result.scalar() or 0,
                "recent_day_bug_count": recent_day_bug_count,
                "bug_pie_data": bug_pie_data,
            }
