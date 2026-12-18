# -*- coding: utf-8 -*-
# @Description : 工作台统计数据访问

from datetime import datetime, timedelta
import json

from sqlmodel import select, func, desc, and_, update

from app.core.db import async_session
from app.models.str_api_document import StrApiDocument
from app.models.str_api_test_case import StrApiTestCase
from app.models.str_test_case import StrTestCase
from app.models.str_test_suite import StrTestSuite
from app.models.str_todo_notice import StrTodoNotice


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

    @staticmethod
    async def get_todo_notices(user_key: str, current_page: int, current_count: int) -> list:
        async with async_session() as session:
            result = await session.execute(
                select(
                    StrTodoNotice.notice_key,
                    StrTodoNotice.todo_type,
                    StrTodoNotice.todo_title,
                    StrTodoNotice.todo_content,
                    StrTodoNotice.todo_status,
                    StrTodoNotice.is_read,
                    StrTodoNotice.biz_type,
                    StrTodoNotice.biz_key,
                    StrTodoNotice.project_key,
                    StrTodoNotice.sender_user_key,
                    StrTodoNotice.receiver_user_key,
                    StrTodoNotice.action_payload,
                    StrTodoNotice.created_at,
                ).where(
                    and_(
                        StrTodoNotice.receiver_user_key == user_key,
                        StrTodoNotice.is_delete == 0,
                        StrTodoNotice.todo_status != "completed",
                    )
                ).order_by(
                    desc(StrTodoNotice.created_at), desc(StrTodoNotice.notice_key)
                ).offset(
                    (current_page - 1) * current_count
                ).limit(current_count)
            )
            notice_list = result.mappings().all()

        parsed_notice_list = []
        for item in notice_list:
            row = dict(item)
            try:
                row["action_payload"] = json.loads(row["action_payload"]) if row["action_payload"] else {}
            except json.JSONDecodeError:
                row["action_payload"] = {}
            parsed_notice_list.append(row)
        return parsed_notice_list

    @staticmethod
    async def unread_overtime(user_key: str):
        # 弹窗按用户汇总，不能受工作台当前页限制。
        async with async_session() as session:
            result = await session.execute(select(StrTodoNotice.notice_key, StrTodoNotice.todo_title).where(
                StrTodoNotice.receiver_user_key == user_key, StrTodoNotice.todo_type == "testing_overtime",
                StrTodoNotice.todo_status == "pending", StrTodoNotice.is_read == 0, StrTodoNotice.is_delete == 0,
            ).order_by(desc(StrTodoNotice.created_at), desc(StrTodoNotice.notice_key)))
            return result.mappings().all()

    @staticmethod
    async def mark_overtime_read(user_key: str, notice_keys: list[str]):
        async with async_session() as session:
            await session.execute(update(StrTodoNotice).where(
                StrTodoNotice.receiver_user_key == user_key, StrTodoNotice.todo_type == "testing_overtime",
                StrTodoNotice.todo_status == "pending", StrTodoNotice.is_read == 0, StrTodoNotice.is_delete == 0,
                StrTodoNotice.notice_key.in_(notice_keys),
            ).values(is_read=1, updated_at=datetime.now()))
            await session.commit()

    @staticmethod
    async def get_todo_notice_count(user_key: str):
        async with async_session() as session:
            result = await session.execute(
                select(func.count(StrTodoNotice.notice_key)).where(
                    and_(
                        StrTodoNotice.receiver_user_key == user_key,
                        StrTodoNotice.is_delete == 0,
                        StrTodoNotice.todo_status != "completed",
                    )
                )
            )
            return result.one()

    @staticmethod
    async def complete_todo_notice(user_key: str, notice_key: str) -> dict:
        try:
            async with async_session() as session:
                await session.execute(
                    update(StrTodoNotice).where(
                        and_(
                            StrTodoNotice.notice_key == notice_key,
                            StrTodoNotice.receiver_user_key == user_key,
                            StrTodoNotice.is_delete == 0,
                        )
                    ).values(
                        todo_status="completed",
                        is_read=1,
                        updated_at=datetime.now(),
                    )
                )
                await session.commit()
            return {"msg": "处理成功"}
        except Exception as e:
            print(e)
            return {"msg": "处理失败"}
