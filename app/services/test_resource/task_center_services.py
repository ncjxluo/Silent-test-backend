"""测试产品、版本、任务分配与看板规则。"""
import json
import logging
import re
from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo
from typing import Union
from uuid import NAMESPACE_URL, uuid4, uuid5

import httpx
from fastapi import HTTPException

from app.dao.systems.zentaousers_dao import ZentaoUserDao
from app.dao.test_resource.task_center_dao import TaskCenterDao
from app.models.str_testing_board import StrTestingBoard as Board
from app.models.str_testing_column import StrTestingColumn as Column
from app.models.str_testing_product import StrTestingProduct as Product
from app.models.str_testing_task import StrTestingTask as Task
from app.models.str_testing_task_log import StrTestingTaskLog as Log
from app.models.str_testing_version import StrTestingVersion as Version
from app.models.str_todo_notice import StrTodoNotice as Todo
from app.schemas.test_resource import task_center_schema as schema
from app.utils.send_message import send_mes
from app.utils.zentao_client import ZentaoClient


class WorkCalendar:
    """按版本快照计算工作时间。同一请求内复用每日时段，日志沿用服务端本地时间。"""

    def __init__(self, config):
        calendar = schema.WorkTime.model_validate(config)
        self.zone = ZoneInfo(calendar.timezone)
        self.weekdays = set(calendar.weekdays)
        self.holidays = set(calendar.holidays)
        self.extra = set(calendar.extra_workdays)
        self.periods = [(time.fromisoformat(a), time.fromisoformat(b)) for a, b in calendar.work_periods]
        self.minutes = sum((b.hour - a.hour) * 60 + b.minute - a.minute for a, b in self.periods)
        self.windows = {}

    def periods_on(self, day):
        if day not in self.windows:
            working = day in self.extra or (day.isoweekday() in self.weekdays and day not in self.holidays)
            self.windows[day] = [
                (datetime.combine(day, a, self.zone).timestamp(), datetime.combine(day, b, self.zone).timestamp())
                for a, b in self.periods
            ] if working else []
        return self.windows[day]

    def seconds(self, start, end):
        day, last = start.astimezone(self.zone).date(), end.astimezone(self.zone).date()
        start_ts, end_ts = start.timestamp(), end.timestamp()
        total = 0
        while day <= last:
            for a, b in self.periods_on(day):
                total += max(0, min(b, end_ts) - max(a, start_ts))
            day += timedelta(days=1)
        return total

    def schedule(self, start, seconds):
        """沿快照的工作时段向后排，返回第一段实际可用时间和结束时间。"""
        day = start.astimezone(self.zone).date()
        cursor = start.timestamp()
        first = None
        while seconds > 0:
            for a, b in self.periods_on(day):
                begin = max(a, cursor)
                if begin >= b:
                    continue
                if first is None:
                    first = datetime.fromtimestamp(begin, self.zone)
                if seconds <= b - begin:
                    return first, datetime.fromtimestamp(begin + seconds, self.zone)
                seconds -= b - begin
            day += timedelta(days=1)
        return start, start

    def remaining(self, now):
        stamp = now.timestamp()
        for a, b in self.periods_on(now.astimezone(self.zone).date()):
            if a <= stamp < b:
                return int(b - stamp)
        return 0


def round_budgets(columns, minutes):
    # 累计占比取整后做差，所有轮次的预算之和严格等于总估时。
    budgets = {}
    ratio = Decimal(0)
    used = 0
    for col in columns:
        if col.column_type == "testing":
            ratio += col.time_ratio
            total = int((minutes * ratio).to_integral_value(rounding=ROUND_HALF_UP))
            budgets[col.column_key] = total - used
            used = total
    return budgets


def work_duration(minutes):
    hours, rest = divmod(minutes, 60)
    if not hours:
        return f"{rest} 分钟"
    return f"{hours} 小时" + (f" {rest} 分钟" if rest else "")


def undo_remaining(segments, now):
    """仅直接拖回原列能撤销。暂停、恢复、改派均会中断撤销窗口。"""
    if len(segments) < 2:
        return 0
    previous, active = segments[-2:]
    if (previous.log_type != "stage" or active.log_type != "stage" or active.left_at is not None
            or previous.column_key == active.column_key or previous.assignee_key != active.assignee_key
            or previous.left_at != active.entered_at):
        return 0
    return max(0, 60 - int((now - active.entered_at).total_seconds()))


def flow_state(task, entries, columns, calendar, now):
    minutes = task["estimate_minutes"]
    budgets = round_budgets(columns, minutes) if minutes else {}
    actual = defaultdict(float)
    history = []
    paused = 0
    # 验收事件只进入时间线，不替换活动段，也不参与工时和误拖判断。
    segments = [log for log, _ in entries if log.log_type in ("stage", "pause")]
    undo_seconds = undo_remaining(segments, now)
    provisional_seconds = 0
    previous = None
    for segment, operator_name in entries:
        action = segment.log_type
        if action == "pause":
            paused += calendar.seconds(segment.entered_at, segment.left_at or now)
        elif action == "stage":
            if previous and previous.log_type == "pause":
                action = "resume"
            elif segment.remark:
                action = "rollback"
            if segment.column_type == "testing":
                seconds = calendar.seconds(segment.entered_at, segment.left_at or now)
                # 新移入的测试段先展示撤销倒计时，确认后从拖入时刻起算，不扣除首分钟。
                if undo_seconds and segment.left_at is None:
                    provisional_seconds = seconds
                else:
                    actual[segment.column_key] += seconds
                if segment.allocated_minutes is not None:
                    budgets[segment.column_key] = segment.allocated_minutes
        history.append(dict(column_key=segment.column_key, column_type=segment.column_type,
                            column_name=segment.column_name, entered_at=segment.entered_at.astimezone(calendar.zone),
                            left_at=segment.left_at.astimezone(calendar.zone) if segment.left_at else None,
                            action=action, remark=segment.remark, operator_name=operator_name))
        if segment.log_type in ("stage", "pause"):
            previous = segment
    active = previous if previous and previous.left_at is None else None
    rounds = [dict(column_key=c.column_key, column_name=c.column_name,
                   allocated_minutes=budgets.get(c.column_key), actual_seconds=int(actual[c.column_key]))
              for c in columns if c.column_type == "testing"]
    forecast = None
    if task["started_at"] and minutes and rounds:
        # 计划始终从首次开测起算，回退或暂停只影响动态预计时间。
        started = task["started_at"].astimezone(calendar.zone)
        cursor = started
        for item in rounds:
            begin, cursor = calendar.schedule(cursor, item["allocated_minutes"] * 60)
            item.update(planned_start=begin, planned_end=cursor)
        completed = task["completed_at"]
        expected = None
        # 临时段已消耗的时间计入预测，避免首分钟内每次刷新都向后推迟。
        remaining = minutes * 60 - sum(actual.values()) - provisional_seconds
        if (not completed and active and active.column_type == "testing"
                and active.log_type == "stage" and remaining > 0):
            _, expected = calendar.schedule(now, remaining)
        forecast = dict(started_at=started, planned_end=cursor, expected_end=expected,
                        completed_at=completed.astimezone(calendar.zone) if completed else None,
                        as_of=now.astimezone(calendar.zone))
    return dict(
        active_log_id=active.id if active else None,
        estimate_days=round(minutes / calendar.minutes, 2) if minutes else None,
        paused=bool(active and active.log_type == "pause"),
        actual_seconds=int(sum(actual.values())), paused_seconds=int(paused),
        tick_seconds=calendar.remaining(now) if active and active.column_type == "testing" else 0,
        undo_seconds=undo_seconds, provisional_seconds=int(provisional_seconds),
        rounds=rounds, forecast=forecast, history=history,
    )


class TaskCenterService:
    @staticmethod
    async def check_overtime():
        async with TaskCenterDao.open() as dao:
            versions = await dao.overtime_versions()
        for key, product_name in versions:
            try:
                await TaskCenterService._check_version_overtime(key, product_name)
            except Exception:
                logging.getLogger(__name__).exception("检查版本测试延期失败，version_key=%s", key)

    @staticmethod
    async def _check_version_overtime(key: str, product_name: str):
        # 与拖动共用版本锁，多个服务进程先后检查时也只生成一次。
        async with TaskCenterDao.open(write=True) as dao:
            version = await dao.version(key, lock=True)
            if not version or version.is_archived:
                return
            board = await dao.board(version.board_key, template=False)
            if not board or not board.overtime_notify:
                return
            tasks = await dao.overtime_tasks(version)
            if not tasks:
                return
            calendar = WorkCalendar(board.work_time_config)
            columns = await dao.columns([version.board_key])
            task_keys = [task.task_key for task, _ in tasks]
            existing = await dao.existing_overtime_keys(task_keys)
            logs = defaultdict(list)
            for log, _ in await dao.task_history(task_keys):
                if log.log_type in ("stage", "pause"):
                    logs[log.task_key].append(log)
            now = datetime.now()
            for task, tester in tasks:
                segments = logs[task.task_key]
                if not segments or undo_remaining(segments, now):
                    continue
                active = segments[-1]
                if active.left_at is not None or active.column_key != task.column_key:
                    continue
                # 只累计当前轮次所有有效测试段和暂停段，不改实际测试工时。
                budget = round_budgets(columns, task.estimate_minutes)[task.column_key]
                occupied = 0
                for segment in segments:
                    if segment.column_key != task.column_key:
                        continue
                    if segment.allocated_minutes is not None:
                        budget = segment.allocated_minutes
                    occupied += calendar.seconds(segment.entered_at, segment.left_at or now)
                if occupied <= budget * 60:
                    continue
                number = f"#{task.correlation_num.lstrip('#')} " if task.correlation_num else ""
                delay = int((occupied - budget * 60) // 60)
                delayed = work_duration(delay) if delay else "不足 1 分钟"
                content = (f"{number}{task.title}\n{active.column_name} · 预估 {work_duration(budget)}"
                           f" · 检查时已延期 {delayed}")
                if active.log_type == "pause" and active.remark:
                    content += f"\n暂停原因：{active.remark}"
                payload = json.dumps(dict(entry_type="testing_overtime", product_key=version.product_key,
                                          version_key=key, task_key=task.task_key,
                                          column_key=task.column_key))
                for receiver in {task.assignee_key, version.creator_key}:
                    if not receiver:
                        continue
                    identity = f"testing_overtime:{task.task_key}:{task.column_key}:{receiver}"
                    notice_key = str(uuid5(NAMESPACE_URL, identity))
                    if notice_key in existing:
                        continue
                    dao.add(Todo(notice_key=notice_key, todo_type="testing_overtime",
                                 todo_title=f"{product_name} · {version.version_num} · {tester or '未知人员'}",
                                 todo_content=content, biz_type="testing_task", biz_key=task.task_key,
                                 receiver_user_key=receiver, action_payload=payload, created_at=now))

    @staticmethod
    async def require_menu(user_key: str):
        if not await TaskCenterDao.has_menu(user_key):
            raise HTTPException(403, "未获得需求任务中心菜单权限")

    @staticmethod
    async def get_options():
        async with TaskCenterDao.open() as dao:
            return await dao.options()

    @staticmethod
    async def get_products(params: schema.PageQuery):
        async with TaskCenterDao.open() as dao:
            return await dao.products(params)

    @staticmethod
    async def save_product(obj: schema.ProductInput):
        async with TaskCenterDao.open(write=True) as dao:
            key = obj.product_key if isinstance(obj, schema.ProductItem) else None
            if key is not None:
                product = await dao.lock_product(key)
                if not product:
                    raise HTTPException(404, "产品不存在")
            if await dao.product_name_taken(obj.product_name, key):
                raise HTTPException(409, "产品名称已存在")
            if key is not None:
                product.product_name = obj.product_name
                if "description" in obj.model_fields_set:
                    product.description = obj.description
            else:
                key = str(uuid4())
                dao.add(Product(product_key=key, **obj.model_dump()))
            return {"product_key": key}

    @staticmethod
    async def delete_product(key: str):
        async with TaskCenterDao.open(write=True) as dao:
            product = await dao.lock_product(key)
            if not product:
                raise HTTPException(404, "产品不存在")
            if await dao.has_versions(key):
                raise HTTPException(409, "产品下仍有版本，无法删除")
            product.is_delete = 1

    @staticmethod
    def _new_board(config: schema.BoardInput, *, template=False, source=None):
        key = str(uuid4())
        board = Board(
            board_key=key, is_template=int(template), source_board_key=source,
            **config.model_dump(mode="json", include=set(schema.BoardInput.model_fields) - {"rounds"}),
        )
        columns = [Column(column_key=str(uuid4()), board_key=key, column_name="待测试",
                          column_type="pending", sort_order=1)]
        for position, item in enumerate(config.rounds, 2):
            columns.append(Column(column_key=str(uuid4()), board_key=key, column_type="testing",
                                  sort_order=position, **item.model_dump()))
        columns.append(Column(column_key=str(uuid4()), board_key=key, column_name="待验收",
                              column_type="acceptance", sort_order=len(columns) + 1))
        return board, columns

    @staticmethod
    async def get_templates(params: schema.PageQuery):
        async with TaskCenterDao.open() as dao:
            total, boards = await dao.templates(params)
            grouped = defaultdict(list)
            for column in await dao.columns([b.board_key for b in boards]):
                grouped[column.board_key].append(column)
            return {"total_count": total, "kanbans": [
                {**b.model_dump(), "columns": grouped[b.board_key]} for b in boards
            ]}

    @staticmethod
    async def add_template(obj: schema.BoardInput):
        board, columns = TaskCenterService._new_board(obj, template=True)
        async with TaskCenterDao.open(write=True) as dao:
            dao.add(board, *columns)
            return {"board_key": board.board_key}

    @staticmethod
    async def delete_template(key: str):
        async with TaskCenterDao.open(write=True) as dao:
            board = await dao.board(key, template=True, lock=True)
            if not board:
                raise HTTPException(404, "看板模板不存在")
            board.is_delete = 1

    @staticmethod
    async def _version(dao, key, actor=None, *, lock=False):
        # 所有版本内的写操作先锁定版本，避免任务分配和版本变更交叉写入。
        version = await dao.version(key, lock=lock or actor is not None)
        if not version:
            raise HTTPException(404, "版本不存在")
        if (lock or actor is not None) and version.is_archived:
            raise HTTPException(409, "归档版本只读")
        if actor is not None and version.creator_key != actor:
            raise HTTPException(403, "仅版本创建人可维护版本和任务分配")
        return version

    @staticmethod
    async def get_version_board(version_key: str):
        async with TaskCenterDao.open() as dao:
            version = await TaskCenterService._version(dao, version_key)
            board = await dao.board(version.board_key, template=False)
            if not board:
                raise HTTPException(404, "版本无看板配置")
            return {**board.model_dump(), "columns": await dao.columns([board.board_key]),
                    "locked": True}

    @staticmethod
    async def edit_template(obj: schema.EditBoard):
        async with TaskCenterDao.open(write=True) as dao:
            board = await dao.board(obj.board_key, template=True, lock=True)
            if not board:
                raise HTTPException(404, "看板模板不存在")
            columns = await dao.columns([board.board_key])
            existing = [(c.column_name, c.time_ratio) for c in columns if c.column_type == "testing"]
            changed = existing != [(item.column_name, item.time_ratio) for item in obj.rounds]
            values = obj.model_dump(mode="json", exclude_unset=True,
                                    include=set(schema.BoardInput.model_fields) - {"rounds"})
            if "work_time_config" in values:
                values["work_time_config"] = obj.work_time_config.model_dump(mode="json")
            if changed:
                rounds = [Column(column_key=str(uuid4()), board_key=board.board_key, column_type="testing",
                                 sort_order=i, **item.model_dump()) for i, item in enumerate(obj.rounds, 2)]
                await dao.replace_rounds(board.board_key, rounds)
            board.sqlmodel_update(values)
            board.updated_at = datetime.now()
            return {"board_key": board.board_key}

    @staticmethod
    async def get_versions(params: schema.VersionQuery):
        async with TaskCenterDao.open() as dao:
            return await dao.versions(params)

    @staticmethod
    async def _assign(dao, version, pending, tasks, actor):
        if not tasks:
            return []
        users = {task.assignee_key for task in tasks}
        if await dao.active_users(users) != users:
            raise HTTPException(400, "存在无效或已停用的测试人员")
        now = datetime.now()
        keys = []
        for item in tasks:
            key = str(uuid4())
            keys.append(key)
            task = Task(task_key=key, version_key=version.version_key,
                        column_key=pending.column_key, **item.model_dump())
            initial = Log(task_key=key, log_type="stage", column_key=pending.column_key,
                          column_type="pending", column_name=pending.column_name,
                          operator_key=actor, assignee_key=item.assignee_key, entered_at=now)
            dao.add(task, initial)
        return keys

    @staticmethod
    async def add_version(actor: str, obj: schema.AddVersion):
        async with TaskCenterDao.open(write=True) as dao:
            if not await dao.lock_product(obj.product_key):
                raise HTTPException(404, "产品不存在")
            if await dao.version_num_taken(obj.product_key, obj.version_num):
                raise HTTPException(409, "当前产品已存在该版本号")
            if obj.message_key and await dao.enabled_channel_url(obj.message_key) is None:
                raise HTTPException(400, "消息通道不存在或已停用")

            source = await dao.board(obj.template_key, template=True, lock=True)
            if not source:
                raise HTTPException(404, "看板模板不存在")
            columns = await dao.columns([source.board_key], lock=True)
            config = schema.BoardInput(
                board_name=source.board_name, board_description=source.board_description,
                work_time_config=source.work_time_config, overtime_notify=source.overtime_notify,
                complete_notify_mode=source.complete_notify_mode,
                rounds=[schema.TestingRound(column_name=c.column_name, time_ratio=c.time_ratio)
                        for c in columns if c.column_type == "testing"],
            )
            board, columns = TaskCenterService._new_board(config, source=obj.template_key)
            version = Version(version_key=str(uuid4()), board_key=board.board_key, creator_key=actor,
                              **obj.model_dump(exclude={"tasks", "template_key"}))
            dao.add(board, *columns, version)
            keys = await TaskCenterService._assign(dao, version, columns[0], obj.tasks, actor)
            return {"version_key": version.version_key, "board_key": board.board_key, "task_keys": keys}

    @staticmethod
    async def edit_version(actor: str, obj: schema.EditVersion):
        async with TaskCenterDao.open(write=True) as dao:
            version = await TaskCenterService._version(dao, obj.version_key, actor)
            changes = obj.model_dump(exclude_unset=True, exclude={"version_key"})
            if obj.version_num and obj.version_num != version.version_num:
                await dao.lock_product(version.product_key)
                if await dao.version_num_taken(version.product_key, obj.version_num, version.version_key):
                    raise HTTPException(409, "当前产品已存在该版本号")
            if obj.message_key and await dao.enabled_channel_url(obj.message_key) is None:
                raise HTTPException(400, "消息通道不存在或已停用")
            version.sqlmodel_update(changes)
            return {"version_key": version.version_key}

    @staticmethod
    async def delete_version(actor: str, key: str):
        async with TaskCenterDao.open(write=True) as dao:
            version = await TaskCenterService._version(dao, key, actor)
            board = await dao.board(version.board_key, template=False, lock=True)
            await dao.close_segments(key, datetime.now())
            await dao.delete_version_tasks(key)
            if board:
                board.is_delete = 1
            version.is_delete = 1

    @staticmethod
    async def dispatch_tasks(actor: str, obj: schema.DispatchTasks):
        async with TaskCenterDao.open() as dao:
            version = await TaskCenterService._version(dao, obj.version_key, actor)
            if isinstance(obj, schema.AcceptanceNotice):
                board = await dao.board(version.board_key, template=False)
                if not board or board.complete_notify_mode != "manual":
                    raise HTTPException(409, "当前版本未开启手动验收通知")
                pending = await dao.pending_acceptance_keys(version)
                if len(obj.task_keys) != len(pending) or set(obj.task_keys) != pending:
                    raise HTTPException(409, "待验收清单已变更，请重新打开通知验收")
            elif not await dao.has_tasks(obj.version_key):
                raise HTTPException(409, "当前版本暂无任务，无法下发通知")
            url = await dao.enabled_channel_url(obj.message_key)
            if not url:
                raise HTTPException(400, "消息通道不可用，请刷新后重新选择")

        # 释放版本锁后再发起网络请求。手动下发不入通知队列，也不自动重试。
        try:
            response = await send_mes(url, obj.content, mention_all=False)
            response.raise_for_status()
            result = response.json()
        except (httpx.HTTPError, httpx.InvalidURL, ValueError):
            raise HTTPException(502, "未确认通知发送结果，请先核对群消息，避免重复发送") from None
        if not isinstance(result, dict) or result.get("errcode") != 0:
            raise HTTPException(502, "群机器人未确认发送成功，请检查消息通道和通知内容")

    @staticmethod
    async def get_tasks(params: schema.TaskQuery):
        async with TaskCenterDao.open() as dao:
            version = await TaskCenterService._version(dao, params.version_key)
            page = await dao.tasks(params)
            if not page["tasks"]:
                return page
            if not version.board_key:
                # 无快照的归档数据保留原始字段，不推断工时或开放流转。
                page["tasks"] = [
                    {**row, "flow": dict(active_log_id=None, estimate_days=None, paused=False,
                                        actual_seconds=0, paused_seconds=0, tick_seconds=0,
                                        undo_seconds=0, rounds=[], history=[])}
                    for row in page["tasks"]
                ]
                return page
            board = await dao.board(version.board_key, template=False)
            if not board:
                raise HTTPException(409, "当前版本缺少看板配置")
            columns = await dao.columns([version.board_key])
            calendar = WorkCalendar(board.work_time_config)
            grouped = defaultdict(list)
            for log, operator in await dao.task_history([row["task_key"] for row in page["tasks"]]):
                grouped[log.task_key].append((log, operator))
            now = datetime.now()
            page["tasks"] = [
                {**row, "flow": flow_state(row, grouped[row["task_key"]], columns, calendar, now)}
                for row in page["tasks"]
            ]
            return page

    @staticmethod
    async def update_task_flow(actor: str, obj: schema.TaskFlow):
        async with TaskCenterDao.open(write=True) as dao:
            version = await TaskCenterService._version(dao, obj.version_key, lock=True)
            task = await dao.lock_task(version.version_key, obj.task_key)
            if not task:
                raise HTTPException(404, "任务不存在")
            acceptance = obj.action in ("accept", "revoke")
            if not acceptance and task.assignee_key != actor:
                raise HTTPException(403, "仅测试人员本人可以操作自己的任务")
            if not acceptance and task.acceptance_status != "pending":
                raise HTTPException(409, "已验收或历史任务不能流转")
            board = await dao.board(version.board_key, template=False)
            columns = await dao.columns([version.board_key])
            by_key = {c.column_key: c for c in columns}
            current = by_key.get(task.column_key)
            if not board or not current:
                raise HTTPException(409, "当前版本看板配置不完整")
            segments = await dao.lock_task_segments(task.task_key)
            active = segments[-1] if segments else None
            if (not active or active.left_at is not None or active.id != obj.active_log_id
                    or active.column_key != task.column_key or active.assignee_key != task.assignee_key):
                raise HTTPException(409, "任务状态已变更，请刷新后重试")
            now = datetime.now()
            if now < active.entered_at:
                raise HTTPException(409, "当前时间早于任务进入时间，请检查服务器时间")

            if acceptance:
                if current.column_type != "acceptance" or active.log_type != "stage":
                    raise HTTPException(409, "仅待验收列的任务可以验收或撤销")
                passing = obj.action == "accept"
                if task.acceptance_status != ("pending" if passing else "passed"):
                    raise HTTPException(409, "验收状态已变更，请刷新后重试")
                task.acceptance_status = "passed" if passing else "pending"
                dao.add(Log(task_key=task.task_key, column_key=current.column_key,
                            column_name=current.column_name, column_type=current.column_type,
                            log_type=obj.action, operator_key=actor, assignee_key=task.assignee_key,
                            entered_at=now, left_at=now, duration_minutes=0))
                return {"outcome": "accepted" if passing else "revoked"}

            calendar = WorkCalendar(board.work_time_config)
            if obj.action == "estimate":
                if current.column_type != "pending" or task.started_at:
                    raise HTTPException(409, "仅开测前可以填写预估人天")
                minutes = int((obj.estimate_days * calendar.minutes).to_integral_value(rounding=ROUND_HALF_UP))
                if not minutes:
                    raise HTTPException(400, "预估工时不足一分钟")
                task.estimate_minutes = minutes
                task.estimate_at = task.estimate_at or now
                return {"outcome": "estimated"}

            paused = active.log_type == "pause"
            if paused != (obj.action == "resume"):
                raise HTTPException(409, "请先恢复暂停的任务" if paused else "任务未暂停")
            target = current
            remark = None
            budget = None
            if obj.action == "move":
                target = by_key.get(obj.target_column_key)
                if not target or abs(target.sort_order - current.sort_order) != 1:
                    raise HTTPException(400, "仅可移至当前版本的相邻阶段")
                if not task.estimate_minutes:
                    raise HTTPException(409, "请先填写预估人天")

                if undo_remaining(segments, now) and segments[-2].column_key == target.column_key:
                    previous = segments[-2]
                    if board.overtime_notify:
                        await dao.finish_overtime([task.task_key], now)
                    await dao.finish_segment(active.id, now, 0, cancelled=True)
                    previous.left_at = previous.duration_minutes = None
                    task.column_key = target.column_key
                    task.completed_at = previous.entered_at if target.column_type == "acceptance" else None
                    if target.column_type == "pending" and not any(
                        s.column_type == "testing" for s in segments[:-1]
                    ):
                        task.started_at = None
                    return {"outcome": "cancelled"}

                rollback = target.sort_order < current.sort_order
                if rollback:
                    if not obj.remark:
                        return {"outcome": "reason_required"}
                    remark = obj.remark
                outcome = "rolled_back" if rollback else "moved"
                if board.overtime_notify and current.column_type == "testing":
                    await dao.finish_overtime([task.task_key], now)
                if target.column_type == "testing":
                    task.started_at = task.started_at or now
                    if not any(s.column_key == target.column_key for s in segments):
                        budget = round_budgets(columns, task.estimate_minutes)[target.column_key]
                task.column_key = target.column_key
                task.completed_at = now if target.column_type == "acceptance" else None
            else:
                if current.column_type != "testing":
                    raise HTTPException(409, "仅测试中的任务可以暂停或恢复")
                outcome = "resumed" if paused else "paused"
                if not paused:
                    remark = obj.remark

            minutes = int(calendar.seconds(active.entered_at, now) // 60)
            await dao.finish_segment(active.id, now, minutes)
            dao.add(Log(task_key=task.task_key, column_key=target.column_key,
                        column_name=target.column_name, column_type=target.column_type,
                        log_type="pause" if obj.action == "pause" else "stage",
                        operator_key=actor, assignee_key=actor, entered_at=now,
                        remark=remark, allocated_minutes=budget))
            return {"outcome": outcome}

    @staticmethod
    async def save_task(actor: str, obj: Union[schema.AddTask, schema.AddTasks, schema.EditTask]):
        async with TaskCenterDao.open(write=True) as dao:
            version = await TaskCenterService._version(dao, obj.version_key, actor)
            columns = await dao.columns([version.board_key])
            if not columns or columns[0].column_type != "pending":
                raise HTTPException(409, "当前版本缺少待测试列")
            pending = columns[0]
            if isinstance(obj, schema.AddTasks):
                keys = await TaskCenterService._assign(dao, version, pending, obj.tasks, actor)
                return {"version_key": version.version_key, "task_keys": keys}

            values = obj.model_dump(include=set(schema.TaskInput.model_fields), exclude_unset=True)
            if not isinstance(obj, schema.EditTask):
                keys = await TaskCenterService._assign(dao, version, pending, [schema.TaskInput(**values)], actor)
                return {"version_key": version.version_key, "task_key": keys[0]}

            task = await dao.lock_task(version.version_key, obj.task_key)
            if not task:
                raise HTTPException(404, "任务不存在")
            if task.started_at or task.column_key != pending.column_key:
                raise HTTPException(409, "已开测的任务不能直接修改分配")
            if task.assignee_key != obj.assignee_key:
                if not await dao.active_users([obj.assignee_key]):
                    raise HTTPException(400, "测试人员不存在或已停用")
                now = datetime.now()
                await dao.close_segments(version.version_key, now, task.task_key)
                dao.add(Log(task_key=task.task_key, column_key=pending.column_key, column_type="pending",
                            column_name=pending.column_name, log_type="stage", operator_key=actor,
                            assignee_key=obj.assignee_key, entered_at=now))
                task.estimate_minutes = task.estimate_at = None
            task.sqlmodel_update(values)
            return {"version_key": version.version_key, "task_key": task.task_key}

    @staticmethod
    async def delete_task(actor: str, obj: schema.TaskKey):
        async with TaskCenterDao.open(write=True) as dao:
            await TaskCenterService._version(dao, obj.version_key, actor)
            task = await dao.lock_task(obj.version_key, obj.task_key)
            if not task:
                raise HTTPException(404, "任务不存在")
            await dao.close_segments(obj.version_key, datetime.now(), obj.task_key)
            task.is_delete = 1

    @staticmethod
    async def get_story_detail(story_id: str, current_user_key: str, fields: str = None) -> dict:
        """获取需求详情：调禅道拿 story，提取 realname 并替换 spec 内图片路径
        fields: 可选 "realname"，仅返回 realname 不返回 spec（用于 hover 预览场景）
        """
        zentao_user = await ZentaoUserDao.get_zentao_one_user(current_user_key)
        if not zentao_user:
            return {"msg": "未绑定禅道账号，请先在系统设置-禅道用户中绑定"}

        client = ZentaoClient(zentao_user[0]["zentao_username"], zentao_user[0]["zentao_password"])
        token = await client.get_token()
        if not token:
            return {"msg": "禅道认证失败"}

        story_data = await client.get_story_detail(token, story_id)
        if not story_data or "id" not in story_data:
            return {"msg": "需求不存在或无权限访问"}

        # 优先 assignedTo，为 null 回退 openedBy
        assigned_to = story_data.get("assignedTo")
        realname = assigned_to.get("realname") if assigned_to else None
        if not realname:
            opened_by = story_data.get("openedBy")
            realname = opened_by.get("realname", "") if opened_by else ""

        # fields=realname 时只返回 realname，跳过 spec 解析
        if fields == "realname":
            return {"realname": realname}

        # 替换 spec 内图片 src：http://192.168.1.212/zentao/file-read-115686.png -> /api/v1/zentao/static/115686?ext=png
        spec = story_data.get("spec", "") or ""
        spec = re.sub(
            r'https?://[^/]+/zentao/file-read-(\d+)\.(\w+)',
            lambda m: f"/api/v1/zentao/static/{m.group(1)}?ext={m.group(2)}",
            spec
        )

        return {"realname": realname, "spec": spec}

    @staticmethod
    async def get_static_file(file_id: str, ext: str):
        """获取禅道静态文件（图片）二进制流：图片接口不鉴权，用任意一个禅道账号取 token"""
        zentao_user = await ZentaoUserDao.get_zentao_any_user()
        if not zentao_user:
            return None
        client = ZentaoClient(zentao_user[0]["zentao_username"], zentao_user[0]["zentao_password"])
        token = await client.get_token()
        if not token:
            return None
        return await client.get_static_file(token, file_id, ext)
