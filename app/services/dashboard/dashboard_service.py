# -*- coding: utf-8 -*-
# @Time    : 2026/2/28 16:15
# @Author  : lwc
# @File    : dashboard_service.py
# @Description : 仪表盘中的业务逻辑

from datetime import datetime, timedelta
from typing import Optional

from app.dao.dashboard.dashboard_dao import DashboardDao
from app.dao.systems.manage_dao import ManageDao

class DashboardService:

    _iface_statistics_cache: Optional[dict] = None
    _iface_statistics_cache_expired_at: Optional[datetime] = None

    @staticmethod
    async def get_notice() -> dict:
        data = await ManageDao.get_notice()
        return data

    @staticmethod
    async def get_memos(user_key:str, current_page:int, current_count:int) -> dict:
        memos = await ManageDao.get_memos(user_key, current_page, current_count)
        total_count = await ManageDao.get_memos_count(user_key)
        return {"total_count": total_count[0], "memos": memos}

    @staticmethod
    async def add_memo(user_key:str, memo_title:str, memo_content:str, memo_level:str, memo_complete:str) -> dict:
        data = await ManageDao.add_memo(user_key, memo_title, memo_content, memo_level, memo_complete)
        return data

    @staticmethod
    async def del_memo(memo_key:str) -> dict:
        data = await ManageDao.del_memo(memo_key)
        return data

    @staticmethod
    async def edit_memo(memo_key:str, memo_complete:str) -> dict:
        data = await ManageDao.edit_memo(memo_key, memo_complete)
        return data

    @staticmethod
    async def get_todo_notices(user_key: str, current_page: int, current_count: int) -> dict:
        notice_list = await DashboardDao.get_todo_notices(user_key, current_page, current_count)
        total_count = await DashboardDao.get_todo_notice_count(user_key)
        alerts = await DashboardDao.unread_overtime(user_key) if total_count[0] else []
        return {"total_count": total_count[0], "notice_list": notice_list, "overtime_alerts": alerts}

    @staticmethod
    async def mark_overtime_read(user_key: str, notice_keys: list[str]):
        await DashboardDao.mark_overtime_read(user_key, notice_keys)

    @staticmethod
    async def complete_todo_notice(user_key: str, notice_key: str) -> dict:
        data = await DashboardDao.complete_todo_notice(user_key, notice_key)
        return data

    @staticmethod
    async def get_iface_automation_statistics() -> dict:
        now = datetime.now()
        if (
            DashboardService._iface_statistics_cache
            and DashboardService._iface_statistics_cache_expired_at
            and DashboardService._iface_statistics_cache_expired_at > now
        ):
            return DashboardService._iface_statistics_cache

        data = await DashboardDao.get_iface_automation_statistics()
        DashboardService._iface_statistics_cache = data
        DashboardService._iface_statistics_cache_expired_at = now + timedelta(seconds=60)
        return data
