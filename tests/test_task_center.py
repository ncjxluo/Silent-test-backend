"""任务中心离线接口测试。只使用进程内 SQLite，不运行应用启动逻辑或连接 STR 数据库。"""
import asyncio
import unittest
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, ReadTimeout, Request, Response
from sqlalchemy import Integer, MetaData, Text, create_engine, event, select, update
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateTable

from app.api.v1.test_resource.task_center import router
from app.api.v1.dashboard.dashboard import router as dashboard
from app.core.dependencies import get_current_user
from app.dao.test_resource import task_center_dao as dao
from app.models.str_testing_notification import StrTestingNotification
from app.services.test_resource.task_center_services import TaskCenterService


MODELS = (dao.Product, dao.Version, dao.Task, dao.Board, dao.Column, dao.Log, StrTestingNotification)
BOARD = {"board_name": "两轮", "rounds": [
    {"column_name": "一轮", "time_ratio": 0.7}, {"column_name": "二轮", "time_ratio": 0.3},
]}
ONE = [{"column_name": "回归", "time_ratio": 1}]
CARD = {"title": "查询", "assignee_key": "tester", "correlation_num": "2496"}


class TaskCenterTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_engine("sqlite://")
        self.addCleanup(self.engine.dispose)
        metadata = MetaData()
        for model in (*MODELS, dao.Todo, dao.User, dao.Message, dao.StrSysMenu, dao.StrSysRole,
                      dao.StrSysUserRole, dao.StrSysRoleMenu):
            table = model.__table__.to_metadata(metadata)
            for col in table.c:
                if isinstance(col.type, (mysql.TINYINT, mysql.INTEGER)) or col.name == "id":
                    col.type = Integer()
                elif isinstance(col.type, mysql.LONGTEXT):
                    col.type = Text()
        metadata.create_all(self.engine)
        with Session(self.engine) as db:
            db.add_all([
                dao.User(user_key=k, nickname=k, username=k, status=int(k != "disabled"))
                for k in ("owner", "tester", "disabled", "other")
            ])
            db.add_all([
                dao.Message(mes_key="channel", mes_name="通知", mes_url="secret", mes_info=""),
                dao.Message(mes_key="off", mes_name="停用", mes_url="secret", mes_info="", is_enable=0),
                dao.StrSysMenu(menu_key="m", menu_router_name="demandcenter", menu_name="需求任务中心",
                               menu_path="/task", menu_component="TaskCenterPage", menu_icon="list", menu_order=1),
                dao.StrSysRole(role_key="r", role_name="测试", description="测试"),
                dao.StrSysRoleMenu(role_key="r", menu_key="m"),
                dao.StrSysUserRole(role_key="r", user_key="owner"),
                dao.StrSysUserRole(role_key="r", user_key="tester"),
            ])
            db.commit()

        @asynccontextmanager
        async def session():
            with Session(self.engine, autoflush=False, expire_on_commit=False) as db:
                wrapped = AsyncMock()
                wrapped.add_all = db.add_all
                wrapped.execute.side_effect = db.execute
                wrapped.commit.side_effect = db.commit
                wrapped.rollback.side_effect = db.rollback
                yield wrapped

        self.enterContext(patch.object(dao, "async_session", session))
        self.enterContext(patch("app.dao.dashboard.dashboard_dao.async_session", session))
        self.enterContext(patch("app.utils.str_operation_decorator._record_operation_log_safely", new_callable=AsyncMock))
        self.user = "owner"
        app = FastAPI()
        app.include_router(router, prefix="/task_center")
        app.include_router(dashboard, prefix="/task_center/dashboard")
        app.dependency_overrides[get_current_user] = lambda: self.user
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test/task_center/")
        self.addAsyncCleanup(self.client.aclose)

    async def asyncTearDown(self):
        await asyncio.sleep(0)

    async def post(self, path, payload, status=200):
        res = await self.client.post(path, json=payload)
        self.assertEqual(res.status_code, status, res.text)
        return res.json().get("data")

    async def get(self, path, **params):
        res = await self.client.get(path, params=params)
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["data"]

    async def create_version(self, **values):
        product = await self.post("add_product", {"product_name": "A"})
        if "template_key" not in values:
            values["template_key"] = (await self.post("add_kanban_temp", BOARD))["board_key"]
        return await self.post("add_version", {**product, "version_num": "7.2.3", "tasks": [CARD], **values})

    async def start_wall(self, **values):
        self.clock = self.enterContext(patch("app.services.test_resource.task_center_services.datetime",
                                             wraps=datetime))
        self.clock.now.return_value = datetime(2026, 12, 18, 9, tzinfo=ZoneInfo("Asia/Shanghai")).astimezone().replace(tzinfo=None)
        version = await self.create_version(**values)
        self.version = {"version_key": version["version_key"]}
        board = await self.get("get_version_board", **self.version)
        self.assertEqual(board["complete_notify_mode"], "manual")
        self.columns = [col["column_key"] for col in board["columns"]]
        self.user = "tester"

    async def card(self, index=0):
        return (await self.get("get_tasks", **self.version))["tasks"][index]

    async def flow(self, action, target=None, *, index=0, status=200, **fields):
        task = await self.card(index)
        data = {**self.version, "task_key": task["task_key"], "action": action,
                "active_log_id": task["flow"]["active_log_id"], **fields}
        if target is not None:
            data["target_column_key"] = self.columns[target]
        result = await self.post("update_task_flow", data, status)
        return result["outcome"] if result else None

    async def test_overtime_pause_calendar_recipient_read_and_next_round(self):
        template = await self.post("add_kanban_temp", {**BOARD, "overtime_notify": True})
        await self.start_wall(template_key=template["board_key"])
        await self.flow("estimate", estimate_days=1)
        await self.flow("move", 1)
        self.clock.now.return_value += timedelta(hours=1)
        await self.flow("pause", remark="等待研发修复")
        # 周五 15:36 刚好用完 336 分钟，午休不计入。
        self.clock.now.return_value += timedelta(hours=5, minutes=36)
        await TaskCenterService.check_overtime()
        self.assertEqual((await self.get("dashboard/get_todo_notice"))["total_count"], 0)
        self.clock.now.return_value += timedelta(minutes=1)
        await TaskCenterService.check_overtime()
        await TaskCenterService.check_overtime()
        page = await self.get("dashboard/get_todo_notice")
        self.assertEqual(page["total_count"], 1)
        todo = page["notice_list"][0]
        self.assertEqual(todo["todo_title"], "A · 7.2.3 · tester")
        self.assertIn("等待研发修复", todo["todo_content"])
        self.assertIn("延期 1 分钟", todo["todo_content"])
        task = await self.card()
        self.assertEqual(task["flow"]["actual_seconds"], 3600)
        self.assertEqual(todo["action_payload"]["task_key"], task["task_key"])
        self.assertEqual(todo["action_payload"]["column_key"], self.columns[1])
        self.assertEqual(len(page["overtime_alerts"]), 1)
        self.user = "owner"
        owner_key = (await self.get("dashboard/get_todo_notice"))["overtime_alerts"][0]["notice_key"]
        self.user = "tester"
        await self.post("dashboard/mark_overtime_read", {"notice_keys": [owner_key, todo["notice_key"]]})
        page = await self.get("dashboard/get_todo_notice")
        self.assertEqual(page["overtime_alerts"], [])
        self.assertEqual(page["notice_list"][0]["is_read"], 1)
        await self.post("dashboard/complete_todo_notice", {"notice_key": todo["notice_key"]})
        await TaskCenterService.check_overtime()
        self.assertEqual((await self.get("dashboard/get_todo_notice"))["total_count"], 0)
        self.user = "owner"
        self.assertEqual(len((await self.get("dashboard/get_todo_notice"))["overtime_alerts"]), 1)
        self.user = "tester"
        await self.flow("resume")
        await self.flow("move", 2)
        self.clock.now.return_value += timedelta(days=2)
        await TaskCenterService.check_overtime()
        with Session(self.engine) as db:
            self.assertEqual(db.query(dao.Todo).count(), 2)
            self.assertEqual(db.query(dao.Todo).filter_by(todo_status="completed").count(), 2)
        self.clock.now.return_value += timedelta(hours=17, minutes=25)
        await TaskCenterService.check_overtime()
        page = await self.get("dashboard/get_todo_notice")
        self.assertEqual(page["notice_list"][0]["action_payload"]["column_key"], self.columns[2])
        await self.flow("move", 3)
        self.assertEqual((await self.get("dashboard/get_todo_notice"))["total_count"], 0)

    async def test_overtime_one_receiver_pagination_rollback_and_deletion(self):
        template = await self.post("add_kanban_temp", {**BOARD, "overtime_notify": True})
        await self.start_wall(template_key=template["board_key"], tasks=[{**CARD, "assignee_key": "owner"}] * 2)
        self.user = "owner"
        for index in range(2):
            await self.flow("estimate", index=index, estimate_days=0.1)
            await self.flow("move", 1, index=index)
        self.clock.now.return_value += timedelta(minutes=25)
        await self.flow("move", 2)
        self.clock.now.return_value += timedelta(minutes=6)
        await self.flow("move", 1, remark="回归失败")
        self.clock.now.return_value += timedelta(minutes=10)
        await TaskCenterService.check_overtime()
        page = await self.get("dashboard/get_todo_notice", current_count=1)
        self.assertEqual(page["total_count"], 2)
        self.assertEqual(len(page["notice_list"]), 1)
        self.assertEqual(len(page["overtime_alerts"]), 2)
        await self.post("del_task", {**self.version, "task_key": (await self.card())["task_key"]})
        self.assertEqual((await self.get("dashboard/get_todo_notice"))["total_count"], 1)
        await self.post("del_version", self.version)
        self.assertEqual((await self.get("dashboard/get_todo_notice"))["total_count"], 0)

    async def test_overtime_off_by_default(self):
        await self.start_wall()
        await self.flow("estimate", estimate_days=0.1)
        await self.flow("move", 1)
        self.clock.now.return_value += timedelta(hours=3)
        await TaskCenterService.check_overtime()
        self.assertEqual((await self.get("dashboard/get_todo_notice"))["total_count"], 0)

    async def test_overtime_watchdog_retries_after_eight_hours_and_stops(self):
        from app.api.v1 import time_job
        with patch.object(TaskCenterService, "check_overtime", side_effect=[RuntimeError(), None]) as check, \
                patch.object(time_job.asyncio, "sleep", side_effect=[None, asyncio.CancelledError()]) as sleep, \
                self.assertLogs(time_job.__name__, level="ERROR"), self.assertRaises(asyncio.CancelledError):
            await time_job.testing_overtime_watchdog()
        self.assertEqual(check.await_count, 2)
        self.assertEqual([call.args for call in sleep.await_args_list], [(28800,), (28800,)])

    async def test_gantt_plan_uses_first_start_and_skips_weekend(self):
        await self.start_wall()
        await self.flow("estimate", estimate_days=1.5)
        self.assertIsNone((await self.card())["flow"]["forecast"])
        self.clock.now.return_value += timedelta(hours=6)  # 周五 15:00
        await self.flow("move", 1)
        state = (await self.card())["flow"]
        self.assertEqual(state["rounds"][0]["planned_end"], "2026-12-21T15:24:00+08:00")
        self.assertEqual(state["rounds"][1]["planned_start"], state["rounds"][0]["planned_end"])
        plan = "2026-12-22T10:00:00+08:00"
        self.assertEqual(state["forecast"]["planned_end"], plan)
        self.clock.now.return_value += timedelta(seconds=30)
        self.assertEqual((await self.card())["flow"]["forecast"]["expected_end"], plan)
        await self.flow("move", 0)
        self.assertIsNone((await self.card())["flow"]["forecast"])
        self.clock.now.return_value += timedelta(minutes=59, seconds=30)
        await self.flow("move", 1)
        self.assertEqual((await self.card())["flow"]["forecast"]["planned_end"], "2026-12-22T11:00:00+08:00")

    async def test_gantt_first_minute_does_not_push_deadline_over_weekend(self):
        await self.start_wall()
        await self.flow("estimate", estimate_days=1)
        await self.flow("move", 1)
        self.clock.now.return_value += timedelta(seconds=30, microseconds=500000)
        state = (await self.card())["flow"]
        self.assertEqual(state["provisional_seconds"], 30)
        self.assertEqual(state["forecast"]["expected_end"], "2026-12-18T18:00:00+08:00")

    async def test_gantt_pause_rollback_and_completion(self):
        await self.start_wall()
        await self.flow("estimate", estimate_days=1)
        await self.flow("move", 1)
        self.clock.now.return_value += timedelta(hours=2)
        await self.flow("pause", remark="等待环境")
        self.assertIsNone((await self.card())["flow"]["forecast"]["expected_end"])
        self.clock.now.return_value += timedelta(hours=3)  # 11 点至 14 点只暂停 2 个工作小时
        await self.flow("resume")
        await self.flow("move", 2)
        self.clock.now.return_value += timedelta(hours=1)
        await self.flow("move", 1, remark="补测")
        state = (await self.card())["flow"]
        self.assertEqual(state["history"][-1]["action"], "rollback")
        self.assertEqual(state["forecast"]["planned_end"], "2026-12-18T18:00:00+08:00")
        self.assertEqual(state["forecast"]["expected_end"], "2026-12-21T11:00:00+08:00")
        self.clock.now.return_value += timedelta(hours=1)
        await self.flow("move", 2)
        self.clock.now.return_value += timedelta(hours=68)
        self.assertIsNone((await self.card())["flow"]["forecast"]["expected_end"])
        await self.flow("move", 3)
        forecast = (await self.card())["flow"]["forecast"]
        self.assertEqual(forecast["completed_at"], "2026-12-21T12:00:00+08:00")
        self.assertEqual(forecast["planned_end"], "2026-12-18T18:00:00+08:00")
        self.assertIsNone(forecast["expected_end"])

    async def test_gantt_holiday_extra_workday_and_calendar_timezone(self):
        template = await self.post("add_kanban_temp", {**BOARD, "work_time_config": {
            "timezone": "Asia/Tokyo", "weekdays": [1, 2, 3, 4, 5],
            "holidays": ["2026-12-18"], "extra_workdays": ["2026-12-19"],
        }})
        await self.start_wall(template_key=template["board_key"])
        await self.flow("estimate", estimate_days=1)
        await self.flow("move", 1)
        state = (await self.card())["flow"]
        self.assertEqual(state["forecast"]["started_at"], "2026-12-18T10:00:00+09:00")
        self.assertEqual(state["rounds"][0]["planned_start"], "2026-12-19T09:00:00+09:00")
        self.assertEqual(state["forecast"]["planned_end"], "2026-12-19T18:00:00+09:00")

    async def test_wall_guards_and_estimate(self):
        await self.start_wall()
        self.user = "owner"
        await self.flow("estimate", estimate_days=1, status=403)
        self.user = "tester"
        await self.flow("move", 1, status=409)
        await self.flow("estimate", estimate_days=0, status=422)
        await self.flow("estimate", estimate_days=1.25)
        task = await self.card()
        self.assertEqual(task["estimate_minutes"], 600)
        self.assertEqual([r["allocated_minutes"] for r in task["flow"]["rounds"]], [420, 180])
        await self.flow("pause", remark="等待", status=409)
        await self.flow("move", 2, status=400)
        await self.flow("move", target_column_key="other", status=400)
        await self.flow("move", 1)
        await self.flow("move", 2, active_log_id=task["flow"]["active_log_id"], status=409)
        await self.flow("estimate", estimate_days=2, status=409)
        await self.flow("resume", status=409)
        with Session(self.engine) as db:
            db.execute(update(dao.Version).values(is_archived=1))
            db.commit()
        await self.flow("move", 2, status=409)

    async def test_mistaken_drag_and_real_rollback(self):
        await self.start_wall()
        await self.flow("estimate", estimate_days=1)
        await self.flow("move", 1)
        self.clock.now.return_value += timedelta(seconds=59)
        provisional = (await self.card())["flow"]
        self.assertEqual(provisional["actual_seconds"], 0)
        self.assertEqual(provisional["provisional_seconds"], 59)
        self.assertEqual(await self.flow("move", 0), "cancelled")
        self.assertIsNone((await self.card())["started_at"])
        await self.flow("move", 1)
        self.clock.now.return_value += timedelta(minutes=5)
        await self.flow("move", 2)
        self.clock.now.return_value += timedelta(seconds=59)
        self.assertEqual(await self.flow("move", 1), "cancelled")
        task = await self.card()
        self.assertEqual(task["flow"]["actual_seconds"], 359)
        self.assertEqual(len(task["flow"]["history"]), 2)
        await self.flow("move", 2)
        self.clock.now.return_value += timedelta(seconds=60)
        confirmed = (await self.card())["flow"]
        self.assertEqual(confirmed["actual_seconds"], 419)
        self.assertEqual(confirmed["undo_seconds"], 0)
        self.assertEqual(await self.flow("move", 1), "reason_required")
        self.assertEqual((await self.card())["column_key"], self.columns[2])
        self.assertEqual(await self.flow("move", 1, remark="补测"), "rolled_back")
        self.clock.now.return_value += timedelta(minutes=2)
        await self.flow("move", 2)
        self.clock.now.return_value += timedelta(minutes=1)
        await self.flow("move", 3)
        task = await self.card()
        self.assertEqual(task["flow"]["actual_seconds"], 599)
        self.assertEqual([r["actual_seconds"] for r in task["flow"]["rounds"]], [479, 120])
        self.assertEqual(task["flow"]["history"][3]["remark"], "补测")
        self.assertIsNotNone(task["completed_at"])
        self.clock.now.return_value += timedelta(minutes=2)
        self.assertEqual((await self.card())["flow"]["actual_seconds"], 599)
        await self.flow("move", 2, remark="复查")
        self.assertIsNone((await self.card())["completed_at"])
        self.assertEqual(await self.flow("move", 3), "cancelled")
        self.assertEqual((await self.card())["completed_at"], task["completed_at"])
        with Session(self.engine) as db:
            logs = db.scalars(select(dao.Log)).all()
            self.assertEqual(sum(log.is_cancelled for log in logs), 3)
            self.assertEqual(sum(log.open_slot == 1 for log in logs), 1)
            self.assertEqual(sum(log.allocated_minutes or 0 for log in logs if not log.is_cancelled), 480)

    async def test_acceptance_undo_and_return_to_pending(self):
        template = await self.post("add_kanban_temp", {**BOARD, "rounds": ONE})
        await self.start_wall(template_key=template["board_key"])
        await self.flow("estimate", estimate_days=1)
        await self.flow("move", 1)
        self.assertEqual((await self.card())["flow"]["undo_seconds"], 60)
        self.clock.now.return_value += timedelta(minutes=10)
        await self.flow("move", 2)
        self.clock.now.return_value += timedelta(seconds=30)
        self.assertEqual((await self.card())["flow"]["undo_seconds"], 30)
        self.assertEqual(await self.flow("move", 1), "cancelled")
        task = await self.card()
        self.assertIsNone(task["completed_at"])
        self.assertEqual(task["flow"]["actual_seconds"], 630)
        self.assertEqual(await self.flow("move", 0, remark="等待重新提测"), "rolled_back")
        self.clock.now.return_value += timedelta(minutes=8)
        self.assertEqual((await self.card())["flow"]["actual_seconds"], 630)
        await self.flow("estimate", estimate_days=2, status=409)
        await self.flow("move", 1)
        self.clock.now.return_value += timedelta(seconds=65)
        await self.flow("move", 2)
        final = await self.card()
        self.assertEqual(final["started_at"], task["started_at"])
        self.assertEqual(final["flow"]["actual_seconds"], 695)
        self.assertEqual(final["flow"]["history"][2]["action"], "rollback")
        with Session(self.engine) as db:
            db.execute(update(dao.Task).values(acceptance_status="passed"))
            db.commit()
        await self.flow("move", 1, status=409)

    async def test_acceptance_by_menu_user_preserves_testing_time_and_history(self):
        await self.start_wall()
        await self.flow("accept", status=409)
        await self.flow("estimate", estimate_days=1)
        await self.flow("move", 1)
        self.clock.now.return_value += timedelta(minutes=10)
        await self.flow("move", 2)
        await self.flow("accept", status=409)
        self.clock.now.return_value += timedelta(minutes=5)
        await self.flow("move", 3)
        before = await self.card()
        data = {**self.version, "task_key": before["task_key"], "action": "accept",
                "active_log_id": before["flow"]["active_log_id"]}
        self.user = "other"
        await self.post("update_task_flow", data, 403)
        self.user = "owner"
        await self.flow("revoke", status=409)
        await self.post("update_task_flow", {**data, "active_log_id": data["active_log_id"] + 1}, 409)
        self.assertEqual(await self.flow("accept"), "accepted")
        await self.flow("accept", status=409)
        passed = await self.card()
        self.assertEqual(passed["acceptance_status"], "passed")
        self.assertEqual(passed["column_key"], self.columns[3])
        self.assertEqual(passed["flow"]["active_log_id"], data["active_log_id"])
        self.user = "tester"
        await self.flow("move", 2, status=409)
        self.clock.now.return_value += timedelta(minutes=4)
        self.assertEqual(await self.flow("revoke"), "revoked")
        await self.flow("revoke", status=409)
        task = await self.card()
        self.assertEqual(task["acceptance_status"], "pending")
        self.assertEqual(task["completed_at"], before["completed_at"])
        self.assertEqual(task["flow"]["actual_seconds"], 900)
        events = task["flow"]["history"][-2:]
        self.assertEqual([(e["action"], e["operator_name"]) for e in events],
                         [("accept", "owner"), ("revoke", "tester")])
        self.assertTrue(all(e["entered_at"] == e["left_at"] for e in events))
        self.assertEqual(await self.flow("move", 2, remark="补测"), "rolled_back")
        self.assertEqual((await self.card())["flow"]["actual_seconds"], 900)

    async def test_manual_acceptance_notice_rechecks_whole_version_before_sending(self):
        await self.start_wall(tasks=[CARD, {**CARD, "title": "导出"}, {**CARD, "title": "未开测"}])
        keys = []
        for index in range(2):
            await self.flow("estimate", index=index, estimate_days=1)
            for target in (1, 2, 3):
                await self.flow("move", target, index=index)
            keys.append((await self.card(index))["task_key"])
        data = {**self.version, "message_key": "channel", "content": "请验收导出", "task_keys": keys}
        with patch("app.services.test_resource.task_center_services.send_mes", new_callable=AsyncMock) as send:
            send.return_value = Response(200, json={"errcode": 0}, request=Request("POST", "https://mock.invalid"))
            await self.post("notify_acceptance", data, 403)
            self.user = "owner"
            await self.post("notify_acceptance", {**data, "task_keys": []}, 422)
            await self.post("notify_acceptance", {**data, "task_keys": keys[1:]}, 409)
            await self.flow("accept")
            await self.post("notify_acceptance", data, 409)
            data["task_keys"] = keys[1:]
            await self.post("notify_acceptance", {**data, "message_key": "off"}, 400)
            await self.post("notify_acceptance", data)
            await self.flow("accept", index=1)
            await self.post("notify_acceptance", data, 409)
            send.assert_awaited_once_with("secret", "请验收导出", mention_all=False)
        with Session(self.engine) as db:
            self.assertEqual(db.query(StrTestingNotification).count(), 0)
            self.assertIsNone(db.scalar(select(dao.Version)).message_key)

    async def test_disabled_notification_does_not_block_acceptance(self):
        template = await self.post("add_kanban_temp", {**BOARD, "complete_notify_mode": "none"})
        version = await self.create_version(template_key=template["board_key"])
        self.version = {"version_key": version["version_key"]}
        board = await self.get("get_version_board", **self.version)
        self.columns = [col["column_key"] for col in board["columns"]]
        self.user = "tester"
        await self.flow("estimate", estimate_days=1)
        for target in (1, 2, 3):
            await self.flow("move", target)
        self.user = "owner"
        with patch("app.services.test_resource.task_center_services.send_mes", new_callable=AsyncMock) as send:
            await self.post("notify_acceptance", {**self.version, "message_key": "channel",
                            "content": "请验收", "task_keys": version["task_keys"]}, 409)
            send.assert_not_awaited()
        self.assertEqual(await self.flow("accept"), "accepted")

    async def test_three_round_budgets_and_frozen_calendar(self):
        template = await self.post("add_kanban_temp", {**BOARD, "rounds": [
            {"column_name": "冒烟", "time_ratio": 0.3333},
            {"column_name": "全量", "time_ratio": 0.3333},
            {"column_name": "回归", "time_ratio": 0.3334},
        ]})
        await self.start_wall(template_key=template["board_key"])
        await self.post("edit_kanban_temp", {**template, **BOARD, "work_time_config": {
            "work_periods": [["09:00", "12:00"]],
        }})
        await self.flow("estimate", estimate_days=0.01)
        task = await self.card()
        self.assertEqual(task["estimate_minutes"], 5)
        self.assertEqual([r["allocated_minutes"] for r in task["flow"]["rounds"]], [2, 1, 2])
        for i in range(1, 5):
            await self.flow("move", i)
            self.clock.now.return_value += timedelta(minutes=1)
        self.assertEqual((await self.card())["flow"]["actual_seconds"], 180)

    async def test_pause_with_parallel_tasks(self):
        await self.start_wall(tasks=[CARD, {**CARD, "title": "并行"}])
        for i in range(2):
            await self.flow("estimate", estimate_days=1, index=i)
            await self.flow("move", 1, index=i)
        self.clock.now.return_value += timedelta(minutes=30)
        await self.flow("pause", remark="  ", status=422)
        await self.flow("pause", remark="等待环境")
        await self.flow("move", 2, status=409)
        await self.flow("pause", remark="等待", status=409)
        self.clock.now.return_value += timedelta(hours=4)
        task = await self.card()
        self.assertTrue(task["flow"]["paused"])
        self.assertEqual(task["flow"]["actual_seconds"], 1800)
        self.assertEqual(task["flow"]["paused_seconds"], 3 * 3600)
        self.assertEqual((await self.card(1))["flow"]["actual_seconds"], 12600)
        await self.flow("resume")
        self.clock.now.return_value += timedelta(seconds=30)
        self.assertEqual(await self.flow("move", 0), "reason_required")
        self.assertEqual((await self.card())["flow"]["actual_seconds"], 1830)

    async def test_calendar_weekend_holiday_and_extra_workday(self):
        template = await self.post("add_kanban_temp", {**BOARD, "work_time_config": {
            "holidays": ["2026-12-21"], "extra_workdays": ["2026-12-19"],
            "work_periods": [["09:00", "12:00"], ["13:30", "18:00"]],
        }})
        await self.start_wall(template_key=template["board_key"])
        await self.flow("estimate", estimate_days=1)
        await self.flow("move", 1)
        self.clock.now.return_value += timedelta(days=4, hours=1)
        task = await self.card()
        self.assertEqual(task["estimate_minutes"], 450)
        self.assertEqual(task["flow"]["actual_seconds"], 16 * 3600)
        self.assertEqual(task["flow"]["tick_seconds"], 7200)

    async def test_auth_contract_and_options(self):
        self.user = "other"
        await self.post("add_product", {"product_name": "A"}, 403)
        self.user = "owner"
        options = await self.get("get_options")
        self.assertEqual(options["channels"], [{"mes_key": "channel", "mes_name": "通知"}])
        self.assertEqual({u["user_key"] for u in options["users"]}, {"owner", "tester", "other"})
        self.assertNotIn("secret", str(options))
        paths = (await self.client.get("http://test/openapi.json")).json()["paths"]
        self.assertIn("/task_center/get_story_detail", paths)
        for model in MODELS:
            self.assertIn(model.__tablename__, str(CreateTable(model.__table__).compile(dialect=mysql.dialect())))

    async def test_options_prioritize_testers_without_duplicating_users(self):
        with Session(self.engine) as db:
            db.add_all([
                dao.StrSysRole(role_key="dev", role_name="研发"),
                dao.StrSysRole(role_key="old", role_name="测试", is_delete=1),
                dao.StrSysUserRole(role_key="dev", user_key="tester"),
                dao.StrSysUserRole(role_key="old", user_key="other"),
            ])
            for i, key in enumerate(("other", "tester", "owner"), 1):
                db.execute(update(dao.User).where(dao.User.user_key == key).values(created_at=datetime(2026, 1, i)))
            db.commit()
        users = (await self.get("get_options"))["users"]
        self.assertEqual([u["user_key"] for u in users], ["tester", "owner", "other"])

    async def test_batch_append_is_atomic_and_does_not_notify(self):
        version = await self.create_version(tasks=[])
        key = {"version_key": version["version_key"]}
        tasks = [{**CARD, "title": str(i), "assignee_key": "tester" if i < 6 else "owner",
                  "sort_order": i + 1} for i in range(12)]
        data = {**key, "tasks": tasks}
        self.user = "tester"
        await self.post("add_tasks", data, 403)
        self.user = "owner"
        await self.post("add_tasks", {**key, "tasks": []}, 422)
        await self.post("add_tasks", {**key, "tasks": [CARD, {**CARD, "assignee_key": "disabled"}]}, 400)
        self.assertEqual((await self.get("get_tasks", **key))["total_count"], 0)
        added = await self.post("add_tasks", data)
        rows = (await self.get("get_tasks", **key))["tasks"]
        self.assertEqual([r["task_key"] for r in rows], added["task_keys"])
        self.assertEqual([r["assignee_key"] for r in rows], ["tester"] * 6 + ["owner"] * 6)
        self.assertTrue(all(r["column_type"] == "pending" for r in rows))
        with Session(self.engine) as db:
            self.assertEqual(db.query(dao.Log).filter_by(open_slot=1).count(), 12)
            self.assertEqual(db.query(StrTestingNotification).count(), 0)

    async def test_dispatch_uses_selected_channel_without_saving(self):
        created = await self.create_version()
        data = {"version_key": created["version_key"], "message_key": "channel", "content": " 请填写预估人天 "}
        with patch("app.utils.send_message.httpx.AsyncClient") as client:
            post = client.return_value.__aenter__.return_value.post
            post.return_value = Response(200, json={"errcode": 0}, request=Request("POST", "https://mock.invalid"))
            await self.post("dispatch_tasks", data)
            post.assert_awaited_once_with("secret", json={"msgtype": "text", "text": {"content": "请填写预估人天"}})
        with Session(self.engine) as db:
            version = db.scalar(select(dao.Version))
            self.assertIsNone(version.message_key)
            self.assertIsNone(version.dispatch_content)
            self.assertEqual(db.query(StrTestingNotification).count(), 0)

    async def test_dispatch_checks_owner_tasks_and_active_channel(self):
        created = await self.create_version()
        key = {"version_key": created["version_key"]}
        data = {**key, "message_key": "channel", "content": "请填写预估人天"}
        with patch("app.services.test_resource.task_center_services.send_mes", new_callable=AsyncMock) as send:
            self.user = "tester"
            await self.post("dispatch_tasks", data, 403)
            self.user = "owner"
            await self.post("dispatch_tasks", {**data, "content": "  "}, 422)
            await self.post("dispatch_tasks", {**data, "mes_url": "自定义地址"}, 422)
            await self.post("dispatch_tasks", {**data, "message_key": "off"}, 400)
            await self.post("del_task", {**key, "task_key": created["task_keys"][0]})
            await self.post("dispatch_tasks", data, 409)
            send.assert_not_awaited()

    async def test_dispatch_checks_robot_response_and_never_retries(self):
        created = await self.create_version()
        data = {"version_key": created["version_key"], "message_key": "channel", "content": "下发"}
        request = Request("POST", "https://mock.invalid")
        outcomes = [Response(200, json={"errcode": 1}, request=request),
                    Response(200, text="invalid", request=request), Response(500, request=request),
                    ReadTimeout("secret")]
        with patch("app.services.test_resource.task_center_services.send_mes", side_effect=outcomes) as send:
            for _ in outcomes:
                res = await self.client.post("dispatch_tasks", json=data)
                self.assertEqual(res.status_code, 502)
                self.assertNotIn("secret", res.text)
            self.assertEqual(send.await_count, len(outcomes))

    async def test_products_versions_and_pagination(self):
        a = await self.post("add_product", {"product_name": " A "})
        await self.post("add_product", {"product_name": "A"}, 409)
        b = await self.post("add_product", {"product_name": "B"})
        await self.post("edit_product", {**b, "product_name": "产品 B"})
        self.assertEqual((await self.get("get_products", keyword="B"))["total_count"], 1)
        template = await self.post("add_kanban_temp", BOARD)
        data = {"template_key": template["board_key"], "version_num": "7.2.3", "release_date": "2026-12-18", "message_key": "channel",
                "dispatch_content": "请填写时间", "tasks": [CARD, {**CARD, "title": "新增"}]}
        first = await self.post("add_version", {**a, **data})
        await self.post("add_version", {**a, **data}, 409)
        second = await self.post("add_version", {**b, **data})
        self.assertNotEqual(first["board_key"], second["board_key"])
        self.assertEqual((await self.get("get_versions", current_count=1))["total_count"], 2)
        version = (await self.get("get_versions", **a))["versions"][0]
        self.assertEqual((version["task_count"], version["creator_key"]), (2, "owner"))
        self.assertEqual(version["dispatch_content"], "请填写时间")
        await self.post("del_product", a, 409)
        key = {"version_key": first["version_key"]}
        tasks = await self.get("get_tasks", **key, keyword="2496", current_count=1)
        self.assertEqual((tasks["total_count"], len(tasks["tasks"])), (2, 1))
        self.assertEqual(tasks["tasks"][0]["column_type"], "pending")
        await self.post("del_task", {**key, "task_key": second["task_keys"][0]}, 404)
        await self.post("del_version", key)
        await self.post("del_product", a)
        self.assertEqual((await self.get("get_versions"))["total_count"], 1)
        with Session(self.engine) as db:
            self.assertEqual(db.query(dao.Log).filter_by(open_slot=1).count(), 2)
            self.assertEqual(db.query(StrTestingNotification).count(), 0)

    async def test_version_requires_an_existing_template(self):
        product = await self.post("add_product", {"product_name": "A"})
        data = {**product, "version_num": "7.1"}
        await self.post("add_version", data, 422)
        for key in [None, "", "   "]:
            await self.post("add_version", {**data, "template_key": key}, 422)
        await self.post("add_version", {**data, "template_key": "missing"}, 404)
        template = await self.post("add_kanban_temp", BOARD)
        await self.post("del_kanban_temp", template)
        await self.post("add_version", {**data, "template_key": template["board_key"]}, 404)
        self.assertEqual((await self.get("get_versions"))["total_count"], 0)
        with Session(self.engine) as db:
            self.assertEqual(db.query(dao.Board).filter_by(is_template=0).count(), 0)

    async def test_template_snapshot_is_read_only_from_creation(self):
        template = await self.post("add_kanban_temp", BOARD)
        created = await self.create_version(template_key=template["board_key"], tasks=[])
        key = {"version_key": created["version_key"]}
        snapshot = await self.get("get_version_board", **key)
        original = (await self.get("get_kanban_temp"))["kanbans"][0]
        self.assertEqual(snapshot["source_board_key"], original["board_key"])
        self.assertNotEqual(snapshot["columns"][0]["column_key"], original["columns"][0]["column_key"])
        self.assertTrue(snapshot["locked"])
        paths = (await self.client.get("http://test/openapi.json")).json()["paths"]
        self.assertNotIn("/task_center/edit_version_board", paths)
        await self.post("edit_version_board", {**key, **BOARD}, 404)
        await self.post("edit_kanban_temp", {**BOARD, "board_key": created["board_key"]}, 404)
        await self.post("del_kanban_temp", {"board_key": created["board_key"]}, 404)
        await self.post("edit_version", {**key, "template_key": template["board_key"]}, 422)
        product = (await self.get("get_products"))["products"][0]
        next_version = {"product_key": product["product_key"], "version_num": "7.2.4"}
        await self.post("add_version", {**next_version, "template_key": created["board_key"]}, 404)
        await self.post("edit_kanban_temp", {**template, **BOARD, "rounds": ONE,
                                           "complete_notify_mode": "manual", "work_time_config": {"weekdays": [1, 2]}})
        second = await self.post("add_version", {**next_version, "template_key": template["board_key"]})
        changed = await self.get("get_version_board", version_key=second["version_key"])
        self.assertEqual(len(changed["columns"]), 3)
        self.assertEqual(changed["complete_notify_mode"], "manual")
        self.assertEqual(changed["work_time_config"]["weekdays"], [1, 2])
        self.assertEqual(await self.get("get_version_board", **key), snapshot)
        await self.post("del_kanban_temp", template)
        self.assertEqual(await self.get("get_version_board", **key), snapshot)
        await self.post("add_task", {**key, **CARD})
        self.assertEqual((await self.get("get_tasks", **key))["tasks"][0]["column_key"],
                         snapshot["columns"][0]["column_key"])

    async def test_validation_and_transaction_rollback(self):
        for changes in ({"rounds": []}, {"rounds": [{"column_name": "一轮", "time_ratio": 0.99}]},
                        {"work_time_config": {"work_periods": [["09:00", "12:00"], ["11:00", "13:00"]]}},
                        {"work_time_config": {"weekdays": [8]}}, {"complete_notify_mode": "invalid"}):
            await self.post("add_kanban_temp", {**BOARD, **changes}, 422)
        a = await self.post("add_product", {"product_name": "A"})
        template = await self.post("add_kanban_temp", BOARD)
        base = {**a, "version_num": "1", "template_key": template["board_key"]}
        await self.post("add_version", {**base, "creator_key": "other"}, 422)
        await self.post("add_version", {**base, "tasks": [{**CARD, "estimate_minutes": 100}]}, 422)
        await self.post("add_version", {**base, "message_key": "off"}, 400)
        await self.post("add_version", {**base, "tasks": [CARD, {**CARD, "assignee_key": "disabled"}]}, 400)

        def fail_log(*args):
            raise RuntimeError("模拟初始日志写入失败")

        event.listen(dao.Log, "before_insert", fail_log)
        try:
            with self.assertRaisesRegex(RuntimeError, "日志写入失败"):
                await self.post("add_version", {**base, "tasks": [CARD]})
        finally:
            event.remove(dao.Log, "before_insert", fail_log)
        with Session(self.engine) as db:
            for model in (dao.Version, dao.Task, dao.Log):
                self.assertEqual(db.query(model).count(), 0)
            self.assertEqual(db.query(dao.Board).count(), 1)
            self.assertEqual(db.query(dao.Column).count(), 4)

    async def test_assignment_and_edit_isolation(self):
        created = await self.create_version(tasks=[])
        key = {"version_key": created["version_key"]}
        task = await self.post("add_task", {**key, **CARD})
        with Session(self.engine) as db:
            db.execute(update(dao.Task).values(estimate_minutes=720, estimate_at=datetime.now()))
            db.commit()
        await self.post("edit_version", {**key, "version_name": "补丁"})
        await self.post("edit_version", {**key, "tasks": []}, 422)
        await self.post("edit_task", {**task, **CARD, "title": "改名"})
        with Session(self.engine) as db:
            self.assertEqual(db.scalar(select(dao.Task.estimate_minutes)), 720)
        self.user = "tester"
        await self.post("del_task", task, 403)
        await self.post("edit_version", {**key, "version_num": "伪造"}, 403)
        self.user = "owner"
        await self.post("edit_task", {**task, **CARD, "assignee_key": "owner"})
        with Session(self.engine) as db:
            self.assertIsNone(db.scalar(select(dao.Task.estimate_minutes)))
            logs = db.scalars(select(dao.Log).order_by(dao.Log.id)).all()
            self.assertEqual([(log.assignee_key, log.open_slot) for log in logs], [("tester", None), ("owner", 1)])
        await self.post("del_task", task)
        self.assertEqual((await self.get("get_tasks", **key))["total_count"], 0)
        with Session(self.engine) as db:
            db.execute(update(dao.Version).values(is_archived=1))
            db.commit()
        await self.post("add_task", {**key, **CARD}, 409)
        await self.post("del_version", key, 409)
        self.assertEqual((await self.get("get_versions", is_archived=True))["total_count"], 1)

    async def test_partial_updates_and_duplicate_numbers(self):
        first = await self.create_version(message_key="channel", dispatch_content="版本下发")
        key = {"version_key": first["version_key"]}
        product = (await self.get("get_products"))["products"][0]
        template = (await self.get("get_kanban_temp"))["kanbans"][0]
        await self.post("add_version", {"product_key": product["product_key"], "version_num": "7.2.4",
                                        "template_key": template["board_key"]})
        await self.post("edit_version", {**key, "version_num": "7.2.4"}, 409)
        await self.post("edit_version", {**key, "message_key": None})
        version = (await self.get("get_versions", **key))["versions"][0]
        self.assertEqual((version["version_num"], version["dispatch_content"]), ("7.2.3", "版本下发"))
        self.assertIsNone(version["message_key"])
        await self.post("edit_task", {**key, "task_key": first["task_keys"][0], "title": "改名", "assignee_key": "tester"})
        task = (await self.get("get_tasks", **key, keyword="改名"))["tasks"][0]
        self.assertEqual(task["correlation_num"], "2496")

    async def test_story_detail_does_not_need_a_real_zentao_session(self):
        with patch("app.services.test_resource.task_center_services.ZentaoUserDao.get_zentao_one_user",
                   new_callable=AsyncMock, return_value=[]) as lookup:
            result = await self.get("get_story_detail", story_id="2496")
            lookup.assert_awaited_once_with("owner")
            self.assertIn("未绑定", result["msg"])
