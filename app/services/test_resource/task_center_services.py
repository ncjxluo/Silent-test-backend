# -*- coding: utf-8 -*-
# @Time    : 2026/3/9 17:22
# @Author  : lwc
# @File    : task_center_services.py
# @Description :
from app.dao.message_center.message_dao import MessageDao
from app.dao.test_resource.task_center_dao import TaskCenterDao
import uuid
from typing import List
from itertools import groupby
from datetime import datetime, timedelta
import re

from app.dao.systems.zentaousers_dao import ZentaoUserDao
from app.utils.my_util import is_empty
from app.utils.send_message import send_mes
from app.utils.zentao_client import ZentaoClient

class TaskCenterService:
    @staticmethod
    def _calculate_weekday_duration_days(start_at: datetime, end_at: datetime) -> float:
        """按时间片累计周一到周五时长，避免通过整段减法重复扣除周末。"""
        if not start_at or not end_at or end_at <= start_at:
            return 0.0

        total_seconds = 0.0
        cursor = start_at
        while cursor < end_at:
            next_day_start = datetime.combine(
                (cursor + timedelta(days=1)).date(),
                datetime.min.time()
            )
            segment_end = min(end_at, next_day_start)
            if cursor.weekday() < 5:
                total_seconds += (segment_end - cursor).total_seconds()
            cursor = segment_end

        return round(total_seconds / 86400, 1)

    @staticmethod
    async def add_kanban_temp(board_name:str, kanban_columns:List, board_description:str) -> dict:

        board_key = str(uuid.uuid4())
        for item in kanban_columns:
            item["column_key"] = str(uuid.uuid4())
        data = await TaskCenterDao.add_kanban_temp(board_key, board_name, kanban_columns, board_description)
        return data

    @staticmethod
    async def get_kanban_temp(k_name:str, current_page:int, current_count:int) -> dict:
        data = await TaskCenterDao.get_kanban_temp(k_name, current_page, current_count)
        grouped = groupby(data, key=lambda x: x["board_key"])
        result_list = []
        for board_key, group in grouped:
            dic1 = dict()
            dic1["board_key"] = board_key
            c_count = 0
            c_lis = list()
            for item1 in group:
                dic1["board_name"] = item1.board_name
                dic1["board_description"] = item1.board_description
                c_count = c_count + 1
                c_lis.append(item1)
            dic1["kanban_columns"] = str(c_count)
            dic1["child_item"] = c_lis
            result_list.append(dic1)
        total_count = await TaskCenterDao.get_kanban_temp_count(k_name)
        return {"total_count": total_count[0], "kanbans": result_list}

    @staticmethod
    async def edit_kanban_temp(board_key:str, board_name:str, kanban_columns:List, board_description:str) -> dict:

        data = await TaskCenterDao.edit_kanban_temp(board_key, board_name, kanban_columns, board_description)
        return data

    @staticmethod
    async def del_kanban_temp(board_key:str) -> dict:
        data = await TaskCenterDao.del_kanban_temp(board_key)
        return data

    @staticmethod
    async def del_kanban_column(column_key:str) -> dict:
        data = await TaskCenterDao.del_kanban_column(column_key)
        return data

    @staticmethod
    async def add_task(task_name: str, task_num: int, version_num: str, release_time: str,
                       is_complete:str, board_key:str, task_details: List) -> dict:
        first_place = await TaskCenterDao.get_kanban_position_column_key(board_key, '1')
        first_column_key = first_place[0]
        task_key = str(uuid.uuid4())
        for item in task_details:
            item["task_details_key"] = str(uuid.uuid4())
            item["board_key"] = board_key
            item["column_key"] = first_column_key
        data = await TaskCenterDao.add_task(
            task_key, task_name, task_num, version_num, release_time, is_complete, task_details
        )
        return data

    @staticmethod
    async def send_task_message(message_info: dict):
        if is_empty(message_info.get("message_content")):
            return
        message_channel = await MessageDao.get_message(message_info.get("message_key"))
        await send_mes(message_channel[0].mes_url, message_info.get('message_content'))

    @staticmethod
    async def edit_task(task_key: str,task_name: str, task_num: int, version_num: str, release_time: str, board_key:str, task_details: List) -> dict:
        first_place = await TaskCenterDao.get_kanban_position_column_key(board_key, '1')
        first_column_key = first_place[0]
        data = await TaskCenterDao.edit_task(task_key, task_name, task_num, version_num, release_time, board_key, first_column_key, task_details)
        return data

    @staticmethod
    async def del_task(task_key:str) -> dict:
        data = await TaskCenterDao.del_task(task_key)
        return data

    @staticmethod
    async def del_task_details(task_details_key:str) -> dict:
        data = await TaskCenterDao.del_task_details(task_details_key)
        return data


    @staticmethod
    async def get_tasks(task_label_name:str, task_condition:str, current_page: int, current_count: int) -> dict:
        data = await TaskCenterDao.get_tasks(task_label_name, task_condition, current_page, current_count)
        grouped = groupby(data, key=lambda x: x["task_key"])
        result_list = []
        for board_key, group in grouped:
            dic1 = dict()
            dic1["task_key"] = board_key
            c_lis = list()
            for item in group:
                dic1["task_name"] = item.get("task_name")
                dic1["task_num"] = item.get("task_num")
                dic1["board_key"] = item.get("board_key")
                dic1["version_num"] = item.get("version_num")
                dic1["release_time"] = item.get("release_time")
                dic1["is_complete"] = item.get("is_complete")
                c_lis.append(item)
            dic1["child_item"] = c_lis
            result_list.append(dic1)
        total_count = await TaskCenterDao.get_tasks_count(task_label_name, task_condition)
        return {"total_count": total_count[0], "tasks": result_list}


    @staticmethod
    async def get_kanban_columns_tasks(k_switch:bool, task_key:str, board_key:str, condition:str, current_user_key: str) -> dict:
        data = await TaskCenterDao.get_kanban_columns_tasks(k_switch, task_key, board_key, condition, current_user_key)
        grouped = groupby(data, key=lambda x: x["column_key"])
        result_list = []
        for column_key, group in grouped:
            dic1 = dict()
            dic1["column_key"] = column_key
            c_lis = list()
            for item in group:
                dic1["board_key"] = item.get("board_key")
                dic1["column_name"] = item.get("column_name")
                dic1["sort_order"] = item.get("sort_order")
                dic1["column_status"] = item.get("column_status")
                dic1["time_ratio"] = item.get("time_ratio")
                c_lis.append(item)
            dic1["tasks"] = c_lis
            result_list.append(dic1)
        return {"tasks": result_list}

    @staticmethod
    async def edit_kanban_tasks(task_key: str, task_details_key: str, column_key: str, column_status: str) -> dict:
        res = 0
        data = await TaskCenterDao.edit_kanban_tasks(task_key, task_details_key, column_key, column_status)
        if data == "success":
            task_status = await TaskCenterDao.get_tasks_details_status(task_key)
            if all(v.get("is_complete") == "未开始" for v in task_status):
                status = "未开始"
            elif all(v.get("is_complete") == "已完成" for v in task_status):
                status = "已完成"
            else:
                status = "进行中"
            ts_res = await TaskCenterDao.edit_tasks(task_key, status)
        else:
            res = 1
            ts_res = "unknown"
        if ts_res == "success" and res == 0:
            return {"msg": "编辑成功"}
        else:
            return {"msg": "存在失败情况"}

    @staticmethod
    async def update_acceptance_status(task_key: str, task_details_key: str, acceptance_status: str) -> dict:
        data = await TaskCenterDao.update_acceptance_status(task_key, task_details_key, acceptance_status)
        if data == "success":
            return {"msg": "更新成功"}
        else:
            return {"msg": "更新失败"}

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

    @staticmethod
    async def get_task_column_logs(task_details_key: str) -> dict:
        """获取子任务的列流转历史，含每段停留时长、分配天数、是否超时、是否当前列"""
        rows = await TaskCenterDao.get_task_column_logs(task_details_key)
        now = datetime.now()
        logs = []
        total_elapsed = 0.0
        total_allocated = 0.0
        for row in rows:
            entered_at = row.entered_at
            left_at = row.left_at
            end_at = left_at if left_at else now
            duration_days = TaskCenterService._calculate_weekday_duration_days(entered_at, end_at)
            ratio = float(row.time_ratio) if row.time_ratio else 0
            expect_day = float(row.expect_day) if row.expect_day else 0
            allocated = round(expect_day * ratio, 1) if (ratio and expect_day) else 0
            is_overtime = allocated > 0 and duration_days > allocated
            is_current = left_at is None
            total_elapsed += duration_days
            total_allocated += allocated
            logs.append({
                "column_key": row.column_key,
                "column_name": row.column_name or "",
                "entered_at": entered_at.strftime("%Y-%m-%d %H:%M") if entered_at else "",
                "left_at": left_at.strftime("%Y-%m-%d %H:%M") if left_at else "",
                "duration_days": duration_days,
                "allocated_days": allocated,
                "is_overtime": is_overtime,
                "is_current": is_current,
            })
        return {
            "logs": logs,
            "total_elapsed_days": round(total_elapsed, 1),
            "total_allocated_days": round(total_allocated, 1),
            "expect_day": float(rows[0].expect_day) if rows and rows[0].expect_day else 0,
        }
